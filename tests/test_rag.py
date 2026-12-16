"""Tests for the static-file RAG retriever (src/rag.py).

These exercise retrieval directly (no LLM). They pass in both embeddings mode
(when OPENAI_API_KEY is set) and the offline keyword-fallback mode, because the
assertions check which source document is retrieved rather than exact scores.
"""

import pytest

import rag


@pytest.fixture(scope="module")
def kb() -> rag.KnowledgeBase:
    return rag.KnowledgeBase.build_sync()


def test_chunks_loaded() -> None:
    chunks = rag.load_chunks()
    # 14 topic files, each split into several sections.
    assert len(chunks) >= 14
    assert all(c.source.endswith(".md") and c.title and c.text for c in chunks)


@pytest.mark.asyncio
async def test_retrieves_application_deadline(kb: rag.KnowledgeBase) -> None:
    results = await rag.retrieve(
        kb, "When is the regular decision application deadline?"
    )
    assert results, "expected at least one relevant chunk"
    assert "deadlines_and_key_dates.md" in {r.chunk.source for r in results}


@pytest.mark.asyncio
async def test_retrieves_tuition(kb: rag.KnowledgeBase) -> None:
    results = await rag.retrieve(kb, "How much is undergraduate tuition?")
    assert results
    assert "tuition_and_fees.md" in {r.chunk.source for r in results}


@pytest.mark.asyncio
async def test_retrieves_test_optional_policy(kb: rag.KnowledgeBase) -> None:
    results = await rag.retrieve(kb, "Do I have to submit SAT or ACT scores?")
    assert results
    assert "entrance_exams_and_tests.md" in {r.chunk.source for r in results}


@pytest.mark.asyncio
async def test_offtopic_query_returns_nothing(kb: rag.KnowledgeBase) -> None:
    # A question unrelated to admissions should fall below the relevance
    # threshold so the agent says it doesn't have the info instead of guessing.
    results = await rag.retrieve(kb, "What is the capital of France?")
    assert results == []


def test_format_results_sentinel_on_empty() -> None:
    assert rag.format_results([]).startswith("NO_RESULTS")


@pytest.mark.parametrize(
    ("question", "source"),
    [
        ("How much is tuition?", "tuition_and_fees.md"),
        ("What scholarships are there?", "financial_aid_and_scholarships.md"),
        ("When is the regular decision deadline?", "deadlines_and_key_dates.md"),
        ("Is there an application fee waiver?", "application_fee_and_waivers.md"),
        ("How do I book a campus visit?", "campus_visits_and_contact.md"),
        ("Can the fee be waived?", "application_fee_and_waivers.md"),
        ("What are the hostel fees?", "tuition_and_fees.md"),
    ],
)
def test_keyword_search_ranks_the_right_file_first(question: str, source: str) -> None:
    results = rag.KnowledgeBase(rag.load_chunks()).search_text(question)
    assert results[0].chunk.source == source


@pytest.mark.parametrize(
    "question", ["Can I bring my dog to campus?", "Who won the cricket match?"]
)
def test_keyword_search_refuses_off_topic_questions(question: str) -> None:
    assert rag.KnowledgeBase(rag.load_chunks()).search_text(question) == []
