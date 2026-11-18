"""Generate the README comparisons: no-tools model vs plain run_sql agent vs Halftime Heat.

    uv run scripts/compare.py                # all questions
    uv run scripts/compare.py 0 2            # only questions 0 and 2

Writes docs/comparison.md with every answer and every tool call (the traces).
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import litellm
from agents import Agent, ModelSettings, Runner, SQLiteSession, function_tool

import app

QUESTIONS = [
    # The three README sample queries
    "Were comments on Bad Bunny's halftime show more racist or xenophobic than on the other shows?",
    "Did hostile comments under Bad Bunny's show get more likes than the other comments under it?",
    "Compare JLo and Shakira's 2020 show with Bad Bunny's 2026 show: share of comments in Spanish "
    "and share of comments complaining about the language.",
    # Candidates for the "plain run_sql agent gets it wrong" section
    "How many racist comments are there about Benito?",
    "Which show got the most comments about politics in its first week?",
]

@function_tool
def run_sql(query: str) -> str:
    """Run a DuckDB SQL query and return the results.

    Args:
        query: A DuckDB SQL query.
    """
    return json.dumps(app._run(query), default=str, ensure_ascii=False)


# Same model and database, but no mappings, enums, glossary, entity notes or guardrail.
baseline = Agent(
    name="Plain run_sql agent",
    instructions="Answer questions about a DuckDB database with tables videos and comments. "
                 "Use run_sql to query it.",
    model=app.agent.model,
    model_settings=app.agent.model_settings,
    tools=[run_sql],
)


def no_tools(question: str) -> str:
    return litellm.completion(
        model=app.MODEL, vertex_location="global",
        messages=[{"role": "user", "content": question}],
    ).choices[0].message.content


async def traced(agent, question: str) -> tuple[str, list]:
    hooks = app.RecordToolCalls()
    try:
        result = await Runner.run(agent, question, hooks=hooks, max_turns=app.MAX_TURNS)
        return result.final_output, hooks.tool_calls
    except Exception as e:
        return f"(failed: {type(e).__name__})", hooks.tool_calls


def fmt_trace(calls: list) -> str:
    lines = []
    for c in calls:
        arg = c["args"].get("query") or json.dumps(c["args"])
        result = c["result"] if len(c["result"]) < 600 else c["result"][:600] + " …"
        if c["name"] in ("read_mappings", "read_glossary"):
            result = "(context)"
        lines.append(f"**{c['name']}**\n```sql\n{arg}\n```\n```\n{result}\n```")
    return "\n".join(lines) or "_no tool calls_"


async def main(indexes: list[int]):
    out = ["# Comparisons\n", f"Model: `{app.MODEL}`\n"]
    for i in indexes:
        q = QUESTIONS[i]
        print(f"[{i}] {q}")
        await asyncio.sleep(20)  # stay under the Vertex rate limit
        plain, plain_calls = await traced(baseline, q)
        hooks = app.RecordToolCalls()
        ours = await app.run_agent(q, SQLiteSession(f"compare-{i}"), hooks)
        our_calls = hooks.tool_calls
        out += [
            f"\n## Q{i}. {q}\n",
            "### No tools, no system prompt\n", no_tools(q), "\n",
            "### Plain run_sql agent\n", plain, "\n",
            "<details><summary>Trace</summary>\n\n", fmt_trace(plain_calls), "\n</details>\n",
            "### Halftime Heat\n", ours, "\n",
            "<details><summary>Trace</summary>\n\n", fmt_trace(our_calls), "\n</details>\n",
        ]
    path = Path(__file__).resolve().parent.parent / "docs/comparison.md"
    path.write_text("\n".join(out))
    print(f"Wrote {path}")


if __name__ == "__main__":
    picked = [int(a) for a in sys.argv[1:]] or list(range(len(QUESTIONS)))
    asyncio.run(main(picked))
