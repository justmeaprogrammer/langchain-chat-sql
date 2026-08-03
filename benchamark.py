"""
benchmark.py — measures the LangChain SQL agent's real performance.

Metrics captured per run:
  - latency (wall clock seconds)
  - token usage (prompt / completion / total, pulled from Groq's response)
  - success rate (did it return an answer without hitting an error,
    a parsing failure, or the iteration/time limit?)

Usage:
    export GROQ_API_KEY=your_key_here
    python benchmark.py

Results are printed to stdout and saved as a timestamped JSON file
next to this script, so you can diff runs / models over time.
"""

import os
import time
import json
import statistics
from pathlib import Path
from datetime import datetime

import sqlite3
from sqlalchemy import create_engine
from langchain_classic.sql_database import SQLDatabase
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_classic.agents import create_sql_agent, AgentType
from langchain_groq import ChatGroq
from langchain_core.callbacks import BaseCallbackHandler

from dotenv import load_dotenv
load_dotenv()

# ---------------------------------------------------------------------------
# CONFIG — edit this section
# ---------------------------------------------------------------------------

API_KEY = os.getenv('GROQ_API_KEY')  # do NOT hardcode a real key here
MODEL = "llama-3.3-70b-versatile"
DB_PATH = Path(__file__).parent / "student.db"

# --- Test questions tailored to the STUDENT table
#     (NAME, CLASS, SECTION, MARKS) — mix of easy/medium/hard on purpose
#     so the benchmark actually stresses the agent, not just trivial SELECTs.
TEST_QUESTIONS = [
    # simple lookups
    "display all records",
    "how many students are there",
    "list all student names",

    # filtering
    "which students are in section A",
    "show students with marks above 90",
    "who scored the highest marks",
    "who scored the lowest marks",

    # aggregation
    "what is the average marks in section A",
    "what is the average marks in section B",
    "what is the total marks of all students combined",
    "how many students are in each section",

    # slightly ambiguous / natural phrasing (tests robustness, not just SQL correctness)
    "who are the top scorers",
    "compare average marks between section A and section B",
    "is there any student named Om, what are his marks",
]

RUNS_PER_QUESTION = 1   # bump to 3+ if you want mean/stdev instead of one-shot numbers

# Strings that mean the agent technically returned but actually failed
FAILURE_MARKERS = [
    "agent stopped due to iteration limit",
    "agent stopped due to time limit",
]

# ---------------------------------------------------------------------------
# TOKEN TRACKING
# ---------------------------------------------------------------------------
class TokenTracker(BaseCallbackHandler):
    """Accumulates token usage across every LLM call the agent makes
    for a single question (an agent run can call the LLM many times)."""

    def __init__(self):
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.llm_calls = 0

    def on_llm_end(self, response, **kwargs):
        self.llm_calls += 1
        usage = None
        if response.llm_output:
            usage = response.llm_output.get("token_usage")
        if usage:
            self.prompt_tokens += usage.get("prompt_tokens", 0)
            self.completion_tokens += usage.get("completion_tokens", 0)
            self.total_tokens += usage.get("total_tokens", 0)


# ---------------------------------------------------------------------------
# AGENT SETUP (mirrors app.py's config)
# ---------------------------------------------------------------------------
def build_agent():
    creator = lambda: sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    db = SQLDatabase(create_engine("sqlite:///", creator=creator))

    # streaming=False here on purpose: streamed responses don't reliably
    # populate llm_output/token_usage, which would break the measurement.
    llm = ChatGroq(model=MODEL, groq_api_key=API_KEY, streaming=False)

    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    agent = create_sql_agent(
        llm=llm,
        toolkit=toolkit,
        verbose=False,
        agent_type=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
        max_iterations=10,
        max_execution_time=60,
        handle_parsing_errors=True,
    )
    return agent


def run_single(agent, question):
    tracker = TokenTracker()
    start = time.perf_counter()
    error = None
    answer = None
    try:
        answer = agent.run(question, callbacks=[tracker])
    except Exception as e:
        error = str(e)
    elapsed = time.perf_counter() - start

    success = error is None and answer is not None
    if success and any(m in answer.lower() for m in FAILURE_MARKERS):
        success = False

    return {
        "question": question,
        "success": success,
        "error": error,
        "answer": answer,
        "latency_sec": round(elapsed, 3),
        "llm_calls": tracker.llm_calls,
        "prompt_tokens": tracker.prompt_tokens,
        "completion_tokens": tracker.completion_tokens,
        "total_tokens": tracker.total_tokens,
    }


def main():
    if not API_KEY:
        raise SystemExit(
            "No GROQ_API_KEY found.\n"
            "Run: export GROQ_API_KEY=your_key_here   (then re-run this script)"
        )

    agent = build_agent()
    results = []

    for q in TEST_QUESTIONS:
        for i in range(RUNS_PER_QUESTION):
            print(f"Running: {q!r}  (run {i + 1}/{RUNS_PER_QUESTION})")
            r = run_single(agent, q)
            results.append(r)
            status = "OK" if r["success"] else "FAIL"
            print(f"  -> {status}  latency={r['latency_sec']}s  tokens={r['total_tokens']}")

    n = len(results)
    successes = sum(r["success"] for r in results)
    latencies = [r["latency_sec"] for r in results]
    tokens = [r["total_tokens"] for r in results]

    summary = {
        "model": MODEL,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "num_questions": len(TEST_QUESTIONS),
        "num_runs": n,
        "success_rate_pct": round(100 * successes / n, 1) if n else 0,
        "latency_sec": {
            "mean": round(statistics.mean(latencies), 3) if latencies else 0,
            "median": round(statistics.median(latencies), 3) if latencies else 0,
            "min": round(min(latencies), 3) if latencies else 0,
            "max": round(max(latencies), 3) if latencies else 0,
            "stdev": round(statistics.stdev(latencies), 3) if len(latencies) > 1 else 0,
        },
        "total_tokens": {
            "mean": round(statistics.mean(tokens), 1) if tokens else 0,
            "sum": sum(tokens),
        },
    }

    out = {"summary": summary, "results": results}
    out_path = Path(__file__).parent / f"benchmark_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out_path.write_text(json.dumps(out, indent=2))

    print("\n" + "=" * 50)
    print("SUMMARY")
    print("=" * 50)
    print(json.dumps(summary, indent=2))
    print(f"\nFull results saved to: {out_path}")


if __name__ == "__main__":
    main()