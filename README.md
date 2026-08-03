# LangChain SQL Chat

> Talk to your database. Literally.

Ask a question in plain English — the agent inspects the schema, reasons through it step by step, writes the SQL, runs it, and hands you back an answer. No query syntax required.

![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-Agent-1C3C3C)
![Groq](https://img.shields.io/badge/Groq-llama--3.3--70b-F55036)

---

## How it works

```mermaid
flowchart LR
    U["🧑 User"] -->|"natural language question"| UI["💬 Streamlit Chat UI"]
    UI --> AGENT["🤖 LangChain SQL Agent<br/>(ReAct loop)"]
    AGENT -->|"Thought → Action"| LLM["⚡ Groq<br/>llama-3.3-70b-versatile"]
    LLM -->|"next step"| AGENT
    AGENT -->|"sql_db_list_tables<br/>sql_db_schema<br/>sql_db_query"| DB[("🗄️ SQLite / MySQL")]
    DB -->|"rows"| AGENT
    AGENT -->|"final answer"| UI
    UI -->|"rendered response"| U

    style U fill:#0a0e14,stroke:#2dd4bf,color:#d7dee8
    style UI fill:#10161f,stroke:#2dd4bf,color:#d7dee8
    style AGENT fill:#14524b,stroke:#2dd4bf,color:#d7dee8
    style LLM fill:#0a0e14,stroke:#f0b429,color:#d7dee8
    style DB fill:#10161f,stroke:#2dd4bf,color:#d7dee8
```

The agent doesn't just fire off one SQL query — it reasons in a loop: list tables → inspect schema → draft a query → double-check it → run it → interpret the result. That loop is capped (`max_iterations=10`, `max_execution_time=60s`) so a confused agent fails fast instead of spiraling (see [Known limitations](#known-limitations) — this happened during development with a smaller model).

## Features

- **Natural language → SQL** — no need to know the schema or write queries yourself
- **Two data sources** — a bundled local SQLite database (`student.db`) or your own MySQL connection
- **Live agent trace** — see the agent's thought process (tool calls, intermediate SQL, results) rendered inline via `StreamlitCallbackHandler`
- **Guardrails** — capped iterations (`max_iterations=10`) and execution time (`max_execution_time=60s`) so a confused agent fails fast instead of looping forever
- **Session-persisted chat history** with a one-click reset

## Tech Stack

| Layer | Tool |
|---|---|
| UI | Streamlit |
| Orchestration | LangChain (`langchain_classic`, `langchain_community`) |
| LLM | Groq — `llama-3.3-70b-versatile` |
| Databases | SQLite (local) / MySQL (remote) via SQLAlchemy |

## Setup

```bash
# clone / cd into the project
python -m venv venv
source venv/bin/activate        # or venv\Scripts\activate on Windows

pip install streamlit langchain-classic langchain-community langchain-groq sqlalchemy mysql-connector-python python-dotenv
```

Create a `.env` file in the project root:

```
GROQ_API_KEY=your_groq_api_key_here
```

Get a free Groq API key at [console.groq.com](https://console.groq.com).

## Running the app

```bash
streamlit run app.py
```

- Pick **"Use sqlite 3 database-student.db"** in the sidebar to query the bundled sample DB, or **"connect to your SQL Database"** to point it at your own MySQL instance.
- Type a question in the chat box — e.g. *"which students are in section A"* or *"what is the average marks in section B"*.

## Benchmarking

`benchmark.py` runs the agent against a fixed set of test questions (schema-aware: simple lookups, filters, aggregations, and a few deliberately ambiguous natural-language phrasings) and measures:

- **Latency** — wall-clock time per question (mean / median / min / max / stdev)
- **Token usage** — prompt / completion / total tokens, pulled directly from Groq's response metadata (not estimated)
- **Success rate** — counts a run as failed if it errors out *or* silently hits the iteration/time limit (which LangChain returns as text instead of raising)

A single question can trigger several LLM calls under the hood:

```mermaid
sequenceDiagram
    participant Q as Question
    participant A as Agent
    participant L as Groq LLM
    participant D as Database

    Q->>A: "which students are in section A"
    A->>L: Thought — what tables exist?
    L-->>A: Action: sql_db_list_tables
    A->>D: list tables
    D-->>A: ["STUDENT"]
    A->>L: Thought — what's the schema?
    L-->>A: Action: sql_db_schema
    A->>D: describe STUDENT
    D-->>A: columns + sample rows
    A->>L: Thought — draft + verify query
    L-->>A: Action: sql_db_query_checker
    A->>L: Thought — execute
    L-->>A: Action: sql_db_query
    A->>D: SELECT * FROM STUDENT WHERE SECTION='A'
    D-->>A: rows
    A-->>Q: Final answer
```

This is exactly why token usage matters as a metric here — a single "simple" question can rack up 4-6 LLM round-trips before an answer comes back, which is what the benchmark script is measuring per question.

```bash
python benchmark.py
```

Results print to stdout and save to a timestamped `benchmark_results_*.json` for comparing runs/models over time.

### Results

Run on `llama-3.3-70b-versatile`, 14 questions, 1 run each — measured on 2026-08-04.

| Metric | Value |
|---|---|
| Model | `llama-3.3-70b-versatile` |
| Questions tested | 14 |
| Success rate | **100%** (14/14) |
| Mean latency | 20.95s |
| Median latency | 24.30s |
| Min / Max latency | 2.97s / 30.11s |
| Latency stdev | 8.31s |
| Mean tokens / query | 4,998 |
| Total tokens (full run) | 69,974 |

**Per-question breakdown:**

| Question | Latency (s) | LLM calls | Total tokens |
|---|---|---|---|
| display all records | 5.03 | 6 | 5,517 |
| how many students are there | **2.97** | 6 | 4,615 |
| list all student names | 10.75 | 6 | 4,865 |
| which students are in section A | 24.88 | 6 | 4,959 |
| show students with marks above 90 | 24.27 | 6 | 4,925 |
| who scored the highest marks | 23.04 | 6 | 4,655 |
| who scored the lowest marks | 25.40 | 6 | 5,060 |
| average marks in section A | 23.65 | 6 | 4,723 |
| average marks in section B | 24.58 | 6 | 4,868 |
| total marks of all students | 22.60 | 6 | 4,753 |
| students per section | 25.46 | 6 | 4,890 |
| who are the top scorers | 26.18 | 6 | 5,161 |
| compare avg marks A vs B | **30.11** | **8** | **6,100** |
| is there a student named Om | 24.33 | 6 | 4,883 |

**What the numbers actually say:**

- **Reliability, not speed, is where 70B earns its keep.** Every single question — including the deliberately ambiguous ones ("top scorers", "is there a student named Om") — resolved correctly. Zero parsing failures, zero iteration-limit hits.
- **The agent's loop shape is remarkably consistent**: 12 of 14 questions took exactly **6 LLM calls** (list tables → schema → draft → check → execute → summarize). The one outlier — comparing two sections — needed **8 calls**, because the agent reasoned about section A and section B as two separate sub-queries before synthesizing a comparison. That's a real, measured example of how compound questions cost more than atomic ones.
- **Latency is dominated by reasoning steps, not the SQL itself.** Simple counting ("how many students are there") finished in under 3 seconds, while conceptually similar filtering questions took 8-10x longer — the query itself is trivial in every case; the variance comes from Groq's response time across 6 sequential round-trips, not query complexity.
- **~5,000 tokens per question, for a 4-row table.** That's the real cost of the ReAct loop's schema-introspection overhead (listing tables + fetching schema on every single question, even repeat ones) — a caching layer for schema lookups would be the obvious next optimization if this scaled to a real production database instead of a 4-row demo table.

## Known limitations

- Smaller/faster models (e.g. `llama-3.1-8b-instant`) are noticeably less reliable at the ReAct tool-calling format and prone to looping on `sql_db_query_checker` — `llama-3.3-70b-versatile` was chosen specifically for tool-use reliability over raw speed.
- `max_iterations` / `max_execution_time` are a safety net, not a fix — a genuinely hard question can still burn through several LLM calls (and tokens) before the agent lands on a correct query.
- MySQL mode requires all four connection fields (host, user, password, database) filled in — no partial-connection fallback.

## Project structure

```
.
├── app.py              # Streamlit UI + SQL agent
├── benchmark.py         # Standalone performance benchmark
├── student.db           # Sample SQLite database
└── .env                  # GROQ_API_KEY (not committed)
```