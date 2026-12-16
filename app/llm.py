"""The only module that talks to the model providers (OpenAI and Anthropic)."""

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cache
from typing import Any, TypeVar, cast

import anthropic
from langfuse.openai import OpenAI  # every call goes to Langfuse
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


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class ChatReply:
    """One answer of a chat model that may call tools."""

    content: str
    tool_calls: list[ToolCall]
    message: dict  # the assistant message to append to the conversation
    cost_cents: float
    latency_ms: int
    usage: dict = field(default_factory=dict)


def cost_cents(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached: int = 0,
    written: int = 0,
) -> float:
    price_in, price_out = PRICES.get(model, PRICES[DEFAULT_MODEL])
    billed = (
        input_tokens
        - (0.95 if model == DEFAULT_MODEL else 0.9) * cached
        + 0.25 * written  # read 0.05x or 0.1x, write 1.25x
    )
    return (billed * price_in + output_tokens * price_out) / 1_000_000 * 100


@cache
def _openai() -> OpenAI:
    return OpenAI()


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


def _responses_input(messages: list[dict]) -> list[dict]:
    """Chat-style messages (system, user, assistant, tool) as input items of the Responses API."""
    items: list[dict] = []
    for m in messages:
        if m["role"] == "tool":
            items.append({"type": "function_call_output", "call_id": m["tool_call_id"], "output": m["content"]})
        elif "output" in m:  # the model's own reply: its reasoning, text and tool calls go back unchanged
            items.extend(m["output"])
        else:
            items.append({"role": m["role"], "content": m["content"]})
    return items


def _request(model: str, messages: list[dict], tools: list[dict] | None) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"model": model, "input": _responses_input(messages), "timeout": TIMEOUT}
    if tools:
        kwargs["tools"] = [{"type": "function", **t["function"]} for t in tools]
    return kwargs


def _chat_reply(model: str, response: Any, started: float) -> ChatReply:
    calls = [
        ToolCall(id=item.call_id, name=item.name, arguments=json.loads(item.arguments or "{}"))
        for item in response.output
        if item.type == "function_call"
    ]
    usage = response.usage
    tokens = {
        "input": usage.input_tokens if usage else 0,
        "output": usage.output_tokens if usage else 0,
        "cached": usage.input_tokens_details.cached_tokens if usage else 0,
        "written": usage.input_tokens_details.cache_write_tokens
        if usage
        else 0,
    }
    output = [item.model_dump(exclude={"parsed_arguments"}, exclude_none=True) for item in response.output]
    return ChatReply(
        content=response.output_text,
        tool_calls=calls,
        message={"role": "assistant", "content": response.output_text, "output": output},
        cost_cents=cost_cents(
            model,
            tokens["input"],
            tokens["output"],
            tokens["cached"],
            tokens["written"],
        ),
        latency_ms=round((time.monotonic() - started) * 1000),
        usage=tokens,
    )


def chat(messages: list[dict], tools: list[dict] | None = None, model: str = DEFAULT_MODEL) -> ChatReply:
    """One chat turn with optional function tools (OpenAI models)."""
    started = time.monotonic()
    response = _openai().responses.create(**_request(model, messages, tools))
    return _chat_reply(model, response, started)


EMBEDDING_MODEL = "text-embedding-3-small"  # 1536 numbers per text


def embed(texts: list[str]) -> list[list[float]]:
    """One vector per text. Embed policies and questions with one model."""
    response = _openai().embeddings.create(
        model=EMBEDDING_MODEL, input=texts, timeout=TIMEOUT
    )
    return [item.embedding for item in response.data]


def stream_text(
    messages: list[dict], tools: list[dict] | None = None, model: str = DEFAULT_MODEL
) -> Iterator[tuple[str, Any]]:
    """One model step as a stream. Yields ("text", piece) for every piece of text, then ("reply", ChatReply)."""
    started = time.monotonic()
    with _openai().responses.stream(**_request(model, messages, tools)) as stream:
        for event in stream:
            if event.type == "response.output_text.delta":
                yield "text", event.delta
        final = stream.get_final_response()
    yield "reply", _chat_reply(model, final, started)


if __name__ == "__main__":
    class Greeting(BaseModel):
        text: str

    for name in ("gpt-6.1-terra", "claude-haiku-5-5"):
        result = parse(name, [{"role": "user", "content": "Say hello to a Cargoway customer in one sentence."}], Greeting)
        print(f"{name}: {result.value.text!r} tokens={result.input_tokens}/{result.output_tokens} "
              f"cost={result.cost_cents:.4f} cents latency={result.latency_ms} ms")
