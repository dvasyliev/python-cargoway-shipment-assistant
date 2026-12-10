"""The only module that talks to the model providers (OpenAI and Anthropic)."""

import time
from dataclasses import dataclass
from functools import cache
from typing import Any, TypeVar, cast

import anthropic
import openai
from openai.types.responses import ResponseInputParam
from pydantic import BaseModel

DEFAULT_MODEL = "gpt-6.1-terra"
TIMEOUT = 30.0  # seconds; a slow model must not block a customer for minutes

# USD per one million tokens: (input, output)
PRICES = {
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6-luna": (0.10, 0.50),
    "claude-haiku-5-5": (0.10, 0.50),  # prompts up to 100,000 tokens
}

T = TypeVar("T", bound=BaseModel)


@dataclass
class Parsed:
    """A structured answer with its price tag."""

    value: Any
    input_tokens: int
    output_tokens: int
    cost_cents: float
    latency_ms: int


def cost_cents(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES.get(model, PRICES[DEFAULT_MODEL])
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000 * 100


@cache
def _openai() -> openai.OpenAI:
    return openai.OpenAI()


@cache
def _anthropic() -> anthropic.Anthropic:
    return anthropic.Anthropic()


def parse(model: str, messages: list[dict], schema: type[T]) -> Parsed:
    """Ask a model for an answer that fits a Pydantic schema. Works for OpenAI and Claude models."""
    started = time.monotonic()
    if model.startswith("claude"):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        reply = _anthropic().messages.parse(
            model=model,
            max_tokens=4096,  # thinking tokens count toward this limit too
            system=system,
            messages=[m for m in messages if m["role"] != "system"],
            output_format=schema,
            timeout=TIMEOUT,
        )
        value, tokens_in, tokens_out = reply.parsed_output, reply.usage.input_tokens, reply.usage.output_tokens
    else:
        reply = _openai().responses.parse(
            model=model,
            input=cast("ResponseInputParam", messages),
            text_format=schema,
            timeout=TIMEOUT,
        )
        usage = reply.usage
        value, tokens_in, tokens_out = reply.output_parsed, usage.input_tokens if usage else 0, usage.output_tokens if usage else 0
    return Parsed(
        value=value,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_cents=cost_cents(model, tokens_in, tokens_out),
        latency_ms=round((time.monotonic() - started) * 1000),
    )


if __name__ == "__main__":
    class Greeting(BaseModel):
        text: str

    for name in ("gpt-6.1-terra", "claude-haiku-5-5"):
        result = parse(name, [{"role": "user", "content": "Say hello to a Cargoway customer in one sentence."}], Greeting)
        print(f"{name}: {result.value.text!r} tokens={result.input_tokens}/{result.output_tokens} "
              f"cost={result.cost_cents:.4f} cents latency={result.latency_ms} ms")
