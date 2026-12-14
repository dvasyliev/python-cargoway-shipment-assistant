"""The only module that talks to the model providers."""

import time
from dataclasses import dataclass
from functools import cache
from typing import Any

import anthropic
import openai
from pydantic import BaseModel

DEFAULT_MODEL = "gpt-6.1-terra"
TIMEOUT = 30.0  # seconds

# USD per one million tokens: (input, output)
PRICES = {
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6-luna": (0.10, 0.50),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class Parsed:
    value: Any
    input_tokens: int
    output_tokens: int
    cost_cents: float
    latency_ms: int


def cost_cents(model: str, tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = PRICES[model]
    return (tokens_in * price_in + tokens_out * price_out) / 10_000


@cache
def _openai() -> openai.OpenAI:
    return openai.OpenAI()


@cache
def _anthropic() -> anthropic.Anthropic:
    return anthropic.Anthropic()


def _ask_openai(model: str, messages: list[dict], schema: type[BaseModel]):
    reply = _openai().responses.parse(
        model=model,
        input=messages,
        text_format=schema,
        timeout=TIMEOUT,
    )
    return reply.output_parsed, reply.usage


def _ask_claude(model: str, messages: list[dict], schema: type[BaseModel]):
    system = "\n\n".join(
        m["content"] for m in messages if m["role"] == "system"
    )
    reply = _anthropic().messages.parse(
        model=model,
        max_tokens=4096,
        system=system or anthropic.omit,
        messages=[m for m in messages if m["role"] != "system"],
        output_format=schema,
        timeout=TIMEOUT,
    )
    return reply.parsed_output, reply.usage


def parse(model: str, messages: list[dict], schema: type[BaseModel]) -> Parsed:
    ask = _ask_claude if model.startswith("claude") else _ask_openai
    started = time.monotonic()
    value, usage = ask(model, messages, schema)
    latency_ms = round((time.monotonic() - started) * 1000)
    return Parsed(
        value=value,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_cents=cost_cents(model, usage.input_tokens, usage.output_tokens),
        latency_ms=latency_ms,
    )


if __name__ == "__main__":
    class Greeting(BaseModel):
        text: str

    hello = "Say hello to a Cargoway customer in one sentence."
    for model in ("gpt-6.1-terra", "claude-haiku-5-5"):
        message = {"role": "user", "content": hello}
        result = parse(model, [message], Greeting)
        print(model, result.value.text)
        print(
            f"tokens in={result.input_tokens} out={result.output_tokens} "
            f"cost={result.cost_cents:.4f} cents, {result.latency_ms} ms"
        )
