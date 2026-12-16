"""In-memory RAG over the static knowledge base.

The knowledge base lives as Markdown files in ``src/knowledge_base/``. At build
time each file is split into chunks (one per ``##`` section) and each chunk is
embedded with OpenAI ``text-embedding-3-small``. Retrieval is a cosine-similarity
search over an in-memory NumPy matrix, so no external vector database is needed
(this is the "static files" RAG approach).

If ``OPENAI_API_KEY`` is not available, the knowledge base transparently falls
back to an offline keyword (token-overlap) search so the agent still works
without network access.
"""

from __future__ import annotations

import logging
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

logger = logging.getLogger("rag")

EMBEDDING_MODEL = "text-embedding-3-small"
# LiveKit kills a worker that takes over 10 seconds to start, and a caller won't
# wait long mid-conversation. Past these limits, keyword search takes over.
BUILD_TIMEOUT = 6.0
QUERY_TIMEOUT = 3.0
DEFAULT_KB_DIR = Path(__file__).parent / "knowledge_base"

# Minimum cosine similarity for an embedded chunk to count as relevant. Below
# this, search returns nothing, which makes the agent say it doesn't have the
# information rather than answering from a weak match.
RELEVANCE_THRESHOLD = 0.30
# In keyword fallback mode, a chunk must cover at least this share of the query's
# informative words. Rare words count for more than common ones.
KEYWORD_MIN_COVERAGE = 0.5

# Sentinel returned to the LLM when nothing relevant is found. The instructions
# tell the agent to treat this as "I don't have that" and defer to the office.
NO_RESULTS = (
    "NO_RESULTS: The knowledge base has no information matching this query. "
    "Tell the student you don't have that specific detail and offer to connect "
    "them with the admissions office."
)

_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "is",
    "are",
    "for",
    "on",
    "at",
    "by",
    "with",
    "be",
    "as",
    "it",
    "that",
    "this",
    "these",
    "those",
    "you",
    "your",
    "i",
    "do",
    "does",
    "did",
    "can",
    "could",
    "would",
    "should",
    "what",
    "when",
    "where",
    "which",
    "who",
    "how",
    "why",
    "much",
    "many",
    "my",
    "me",
    "if",
    "from",
    "about",
    "into",
    "there",
    "their",
    "they",
    "we",
    "our",
    "will",
    "have",
    "has",
    "had",
    "was",
    "were",
    "been",
    "but",
    "not",
    "no",
}


# Words callers use that the knowledge base spells differently.
_SYNONYMS = {
    "waive": "waiver",
    "waived": "waiver",
    "hostel": "housing",
    "dorm": "housing",
    "accommodation": "housing",
}


@dataclass
class Chunk:
    """A single retrievable passage from the knowledge base."""

    text: str  # the section body
    source: str  # filename, e.g. "tuition_and_fees.md"
    title: str  # "Doc Title: Section heading"

    def embed_text(self) -> str:
        """Text used for embedding/keyword indexing (title improves matching)."""
        return f"{self.title}\n{self.text}"


@dataclass
class SearchResult:
    chunk: Chunk
    score: float


def load_chunks(docs_dir: Path | str = DEFAULT_KB_DIR) -> list[Chunk]:
    """Load and chunk every Markdown file in ``docs_dir`` by ``##`` heading."""
    docs_dir = Path(docs_dir)
    chunks: list[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        doc_title, sections = _split_markdown(path.read_text(encoding="utf-8"))
        for heading, body in sections:
            body = body.strip()
            if not body:
                continue
            title = f"{doc_title}: {heading}" if heading else doc_title
            chunks.append(Chunk(text=body, source=path.name, title=title))
    if not chunks:
        raise RuntimeError(f"No knowledge base chunks found in {docs_dir}")
    logger.info("Loaded %d knowledge base chunks from %s", len(chunks), docs_dir)
    return chunks


def _split_markdown(raw: str) -> tuple[str, list[tuple[str, str]]]:
    """Return ``(doc_title, [(section_heading, section_body), ...])``."""
    doc_title = ""
    sections: list[tuple[str, str]] = []
    heading = ""
    lines: list[str] = []
    for line in raw.splitlines():
        if line.startswith("## "):
            if lines:
                sections.append((heading, "\n".join(lines)))
            heading = line[3:].strip()
            lines = []
        elif line.startswith("# "):
            doc_title = line[2:].strip()
        else:
            lines.append(line)
    if lines:
        sections.append((heading, "\n".join(lines)))
    return doc_title, sections


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    words = [w for w in words if len(w) > 1 and w not in _STOPWORDS]
    # Light plural handling, so "scholarships" matches "scholarship".
    words = [
        w[:-1] if len(w) > 3 and w[-1] == "s" and w[-2] != "s" else w for w in words
    ]
    return {_SYNONYMS.get(w, w) for w in words}


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class KnowledgeBase:
    """In-memory retriever. Use :meth:`build_sync` to construct one."""

    def __init__(
        self,
        chunks: list[Chunk],
        embeddings: np.ndarray | None = None,
    ) -> None:
        self.chunks = chunks
        self._embeddings = embeddings
        self.mode = "embeddings" if embeddings is not None else "keyword"
        # Built in both modes, so a call can continue if OpenAI stops responding.
        self._keyword_index = [
            (_tokenize(ch.embed_text()), _tokenize(ch.title)) for ch in chunks
        ]

    @classmethod
    def build_sync(cls, docs_dir: Path | str = DEFAULT_KB_DIR) -> KnowledgeBase:
        """Build the knowledge base. Synchronous: call from prewarm or tests.

        Uses OpenAI embeddings when ``OPENAI_API_KEY`` is set, otherwise falls
        back to offline keyword search.
        """
        chunks = load_chunks(docs_dir)
        if os.environ.get("OPENAI_API_KEY"):
            try:
                vectors = _embed_texts_sync([c.embed_text() for c in chunks])
                matrix = _normalize(np.asarray(vectors, dtype=np.float32))
                logger.info(
                    "Knowledge base ready: %d chunks, embeddings mode", len(chunks)
                )
                return cls(chunks, matrix)
            except Exception as exc:  # degrade gracefully to keyword search
                logger.warning(
                    "Embedding build failed (%s); using keyword fallback", exc
                )
        else:
            logger.warning("OPENAI_API_KEY not set; using keyword search fallback")
        return cls(chunks, None)

    def search_vector(
        self, query_vec: list[float], top_k: int = 4
    ) -> list[SearchResult]:
        if self._embeddings is None:
            raise RuntimeError("search_vector requires embeddings mode")
        q = np.asarray(query_vec, dtype=np.float32)
        norm = np.linalg.norm(q)
        if norm > 0:
            q = q / norm
        scores = self._embeddings @ q
        order = np.argsort(-scores)[:top_k]
        return [
            SearchResult(self.chunks[i], float(scores[i]))
            for i in order
            if scores[i] >= RELEVANCE_THRESHOLD
        ]

    def search_text(self, query: str, top_k: int = 4) -> list[SearchResult]:
        q_tokens = _tokenize(query)
        if not q_tokens:
            return []
        total = len(self._keyword_index)
        weights = {}
        for word in q_tokens:
            seen_in = sum(word in tokens for tokens, _ in self._keyword_index)
            weights[word] = math.log((total + 1) / (seen_in + 0.5))
        needed = KEYWORD_MIN_COVERAGE * sum(weights.values())

        scored: list[SearchResult] = []
        for chunk, (tokens, title) in zip(self.chunks, self._keyword_index):
            covered = sum(weights[w] for w in q_tokens & tokens)
            if covered > 0 and covered >= needed:
                # A word in the heading is a strong sign the section is about it.
                bonus = sum(weights[w] for w in q_tokens & title)
                scored.append(SearchResult(chunk, covered + bonus))
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]


def _embed_texts_sync(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(timeout=BUILD_TIMEOUT, max_retries=0)
    resp = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in resp.data]


async def embed_query(text: str) -> list[float]:
    """Embed a single query string. Async so it doesn't block the audio loop."""
    from openai import AsyncOpenAI

    async with AsyncOpenAI(timeout=QUERY_TIMEOUT, max_retries=0) as client:
        resp = await client.embeddings.create(model=EMBEDDING_MODEL, input=[text])
    return resp.data[0].embedding


async def retrieve(kb: KnowledgeBase, query: str, top_k: int = 4) -> list[SearchResult]:
    """Retrieve the most relevant chunks for ``query`` (handles both modes)."""
    if kb.mode == "embeddings":
        try:
            vector = await embed_query(query)
        except Exception as exc:
            logger.warning("Query embedding failed (%s); using keyword search", exc)
        else:
            return kb.search_vector(vector, top_k)
    return kb.search_text(query, top_k)


def format_results(results: list[SearchResult]) -> str:
    """Format retrieved chunks for the LLM, or the NO_RESULTS sentinel."""
    if not results:
        return NO_RESULTS
    return "\n\n".join(f"[{r.chunk.title}]\n{r.chunk.text}" for r in results)
