"""Checks that need no accounts or network access.

A scripted model stands in for the real one, so these cover the wiring between
the agent, its tools and the knowledge base, not how well a real model answers.
"""

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from livekit.agents import AgentSession, llm

import rag
import token_server
from agent import Assistant


class ScriptedLLM(llm.LLM):
    """Calls one tool, then repeats the tool's result as its reply."""

    def __init__(self, tool: str, arguments: dict) -> None:
        super().__init__()
        self.tool = tool
        self.arguments = arguments

    def chat(self, *, chat_ctx, tools=None, conn_options=None, **kwargs):
        return _ScriptedStream(
            self,
            chat_ctx=chat_ctx,
            tools=tools or [],
            conn_options=conn_options or llm.llm.DEFAULT_API_CONNECT_OPTIONS,
        )


class _ScriptedStream(llm.LLMStream):
    async def _run(self) -> None:
        last = self._chat_ctx.items[-1]
        if last.type == "function_call_output":
            delta = llm.ChoiceDelta(role="assistant", content=last.output)
        else:
            call = llm.FunctionToolCall(
                name=self._llm.tool,
                arguments=json.dumps(self._llm.arguments),
                call_id="call_1",
            )
            delta = llm.ChoiceDelta(role="assistant", tool_calls=[call])
        self._event_ch.send_nowait(llm.ChatChunk(id="scripted", delta=delta))


async def _reply(question: str, tool: str, arguments: dict) -> str:
    kb = rag.KnowledgeBase(rag.load_chunks())
    async with ScriptedLLM(tool, arguments) as model, AgentSession() as session:
        await session.start(Assistant(kb=kb, model=model))
        result = await session.run(user_input=question)
        result.expect.next_event().is_function_call(name=tool)
        result.expect.next_event().is_function_call_output(is_error=False)
        message = result.expect.next_event().is_message(role="assistant")
        return message.event().item.text_content


@pytest.mark.asyncio
async def test_agent_answers_from_the_knowledge_base() -> None:
    query = "regular decision deadline"
    reply = await _reply(
        "When is the deadline?", "search_knowledge_base", {"query": query}
    )
    assert "January 15" in reply


@pytest.mark.asyncio
async def test_agent_is_told_when_nothing_matches() -> None:
    reply = await _reply(
        "Who won?", "search_knowledge_base", {"query": "cricket match winner"}
    )
    assert reply.startswith("NO_RESULTS")


@pytest.mark.asyncio
async def test_agent_converts_currency() -> None:
    reply = await _reply(
        "In rupees?", "convert_currency", {"amount_usd": 60, "target_currency": "inr"}
    )
    assert "4980.00 INR" in reply


@pytest.mark.asyncio
async def test_search_survives_an_openai_failure(monkeypatch) -> None:
    async def fail(text: str) -> list[float]:
        raise TimeoutError("no response")

    monkeypatch.setattr(rag, "embed_query", fail)
    chunks = rag.load_chunks()
    kb = rag.KnowledgeBase(chunks, np.ones((len(chunks), 3)))
    results = await rag.retrieve(kb, "application fee")
    assert results[0].chunk.source == "application_fee_and_waivers.md"


def test_token_server_names_the_missing_setting(monkeypatch) -> None:
    for name in ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"):
        monkeypatch.delenv(name, raising=False)
    response = TestClient(token_server.app).post("/getToken", json={})
    assert response.status_code == 503
    assert "is not set" in response.json()["detail"]


def test_token_server_requests_the_agent(monkeypatch) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "s" * 32)
    response = TestClient(token_server.app).post("/getToken", json={})
    assert response.status_code == 200
    token = token_server.api.TokenVerifier("key", "s" * 32).verify(
        response.json()["participant_token"]
    )
    assert token.room_config.agents[0].agent_name == token_server.AGENT_NAME
