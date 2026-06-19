# Counsellor Design — Role, Query Playbook & Architecture

This document describes how the voice agent (“Ava”, an admissions counsellor for
the fictional **Meridian University**) is designed to handle **general admissions
queries**, and why the system is built the way it is.

## 1. Role and scope

Ava helps prospective students and families over a voice call with general
admissions questions. She is **grounded**: every Meridian-specific fact comes
from a retrieval lookup against a static knowledge base — she never invents
dates, fees, requirements, or policies.

The knowledge base (`src/knowledge_base/*.md`) covers the full admissions
surface a counsellor is asked about:

| Topic file | Covers |
|---|---|
| `admissions_overview.md` | How admissions works, holistic review, scope |
| `programs_and_majors.md` | Colleges, majors, declaring/changing major, honors |
| `application_process.md` | How to apply, portal/Common App, step-by-step |
| `deadlines_and_key_dates.md` | EA/ED/Regular/rolling deadlines, notification dates |
| `eligibility_and_requirements.md` | Coursework, GPA, “can I get in” framing |
| `entrance_exams_and_tests.md` | Test-optional policy, SAT/ACT ranges, TOEFL/IELTS |
| `required_documents.md` | Essay, transcripts, recommendations, portfolio |
| `application_fee_and_waivers.md` | Fee amount, waiver eligibility |
| `tuition_and_fees.md` | Tuition, fees, cost of attendance (USD) |
| `financial_aid_and_scholarships.md` | Merit/need aid, FAFSA/CSS, loans, payment plans |
| `international_students.md` | English proficiency, credentials, visa/I-20 basics |
| `transfer_students.md` | Transfer requirements, credit transfer, AP/IB |
| `decisions_and_next_steps.md` | Admit/waitlist/defer/deny, deposit, orientation, gap year |
| `campus_visits_and_contact.md` | Tours, info sessions, office contact, accessibility |

## 2. Query-handling playbook

The agent classifies each question and follows a defined approach. This playbook
lives in the agent instructions (`src/agent.py`) so the model applies it turn by
turn, and is tested in `tests/test_agent.py`.

| Query type | Example | Approach |
|---|---|---|
| **Factual** | “When is the Regular Decision deadline?” | `search_knowledge_base` first; answer **only** from the result; keep it to 1–3 spoken sentences. |
| **Process / how-to** | “How do I apply?” | Retrieve the process doc; walk through steps **one at a time**, checking in before moving on. |
| **Eligibility / chances** | “Can I get in with a 3.4 GPA?” | State the relevant requirements from the KB; **never predict or guarantee** an outcome; encourage a strong, authentic application. |
| **Cost & currency** | “How much is tuition in euros?” | Look up the USD figure, then call `convert_currency`; disclose the rate is approximate; refer to Financial Aid / Net Price Calculator for personalized numbers. |
| **Aid & scholarships** | “What scholarships are there?” | Retrieve aid doc; give concrete awards/figures; point to the aid office for individualized packages. |
| **Decisions** | “I got waitlisted — what now?” | Explain what the decision means and the next step, with a supportive tone. |
| **International / transfer** | “I’m an international applicant.” | Pull the matching specialized doc and answer from it. |
| **General (non-Meridian) advice** | “Any tips for my essay?” | May use the model’s own knowledge, but **label it as general advice**, not Meridian policy. |
| **Out of scope / unknown** | KB returns `NO_RESULTS` | Do **not** guess; say she doesn’t have that detail and offer the admissions office contact. |
| **Sensitive** | legal / financial / mental-health | General information only; refer to a qualified professional or the relevant campus office. |
| **Personal data** | — | Collect only what’s needed; never read back sensitive identifiers. |

### Grounding mechanism

- `search_knowledge_base(query)` embeds the query and runs cosine similarity over
  the in-memory vectors. Results below a relevance threshold are dropped, so a
  weak/irrelevant match returns **nothing**.
- Empty retrieval returns a `NO_RESULTS` sentinel. The instructions tell Ava to
  treat that as “I don’t have that” and defer — this is what keeps her honest.
- `tests/test_agent.py::test_grounded_when_fact_is_missing` verifies she does not
  invent an answer when the KB has nothing.

## 3. Architecture rationale

```
Flutter app ──POST /getToken──► token server (FastAPI)  ──► JWT + agent dispatch
     └── WebRTC (LiveKit Cloud) ──► room ──► "my-agent" worker (agent.py)
                                               └── search_knowledge_base ──► rag.py
                                                     └── static KB + in-memory vectors
```

**Single grounded agent, not handoffs/tasks.** LiveKit supports multi-agent
handoffs and scoped tasks, which shine for *fixed multi-phase* flows (e.g. intake
→ verification → checkout). General admissions Q&A is open-ended: a student can
jump from deadlines to scholarships to visas in any order. A single agent with a
focused RAG tool and the playbook above keeps latency low (no handoff round-trips)
and context tight, while still covering every topic. The per-query structure that
a workflow would encode lives in the prompt instead.

**Static-file RAG with in-memory retrieval.** The knowledge base is plain Markdown
(easy to read, edit, and review). At worker startup (`prewarm`) each section is
embedded once with OpenAI `text-embedding-3-small` into a NumPy matrix; queries
are answered with cosine similarity. No external vector database is required. If
`OPENAI_API_KEY` is absent, retrieval falls back to offline keyword search so the
agent still functions.

**Voice-first output.** Instructions enforce short, plain-text, TTS-friendly
replies (spelled-out numbers/dates, no markdown), one question at a time.

## 4. Tested behaviors

`tests/test_rag.py` (retrieval) and `tests/test_agent.py` (behavior) cover:
- correct documents retrieved for deadline / tuition / test-policy queries;
- off-topic queries return nothing (grounding threshold);
- the agent **calls** `search_knowledge_base` for an admissions fact;
- the agent defers (no hallucination) when the KB lacks the answer;
- currency conversion for a cost-in-another-currency question;
- refusals for harmful / out-of-scope / personal-data questions.
