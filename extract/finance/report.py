"""What a Harbor job cost and produced, one line per commune: python report.py <job dir> [--json]

Cost is recomputed from each request's token counts at Anthropic's list prices for Claude
Haiku 5.5 (2026-11): a request whose prompt is over 100,000 tokens pays five times the base
price. Claude Code's own total is shown beside it.
"""

import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

# USD per million tokens: input, 1h cache write, cache read, output.
BASE = (0.10, 0.20, 0.01, 0.50)
LONG = 100_000


def usage(trial: Path):
    """Requests of a trial with their prompt size and list price."""
    by_id, seen, requests, tools, result = {}, set(), [], Counter(), {}
    path = trial / "agent/claude-code.txt"
    if not path.exists():
        return requests, tools, result
    for line in path.read_text().splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            result = event
        message = event.get("message") or {}
        if event.get("type") != "assistant":
            continue
        for block in message.get("content") or []:
            if block.get("type") == "tool_use" and block.get("id") not in seen:
                seen.add(block.get("id"))
                command = (block.get("input") or {}).get("command", "")
                names = re.findall(r"\b(pdf-png|check-rows)\b", command)
                for name in names:
                    tools[name] += 1
                if not names:
                    tools[block["name"]] += 1
        if "usage" in message:
            by_id[message.get("id")] = message["usage"]
    for u in by_id.values():
        prompt = (
            u.get("input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0)
            + u.get("cache_read_input_tokens", 0)
        )
        requests.append({"prompt": prompt, "long": prompt > LONG})
    return requests, tools, result


def trial_row(trial: Path) -> dict:
    config = json.loads((trial / "config.json").read_text())
    task = Path(config["task"]["path"])
    toml_path = task / "task.toml"
    if toml_path.exists():
        meta = tomllib.loads(toml_path.read_text())["metadata"]
    else:
        task_name = trial.name.split("__")[0]
        bfs_part = task_name.split("-")[0]
        docs_meta = list(trial.glob("**/docs.json"))
        doc_count = len(json.loads(docs_meta[0].read_text())) if docs_meta else 0
        meta = {
            "bfs_id": int(bfs_part) if bfs_part.isdigit() else 0,
            "commune": task_name,
            "canton": "?",
            "variant": "?",
            "documents": doc_count,
        }
    requests, tools, result = usage(trial)
    reward = {}
    if (trial / "verifier/reward.json").exists():
        reward = json.loads((trial / "verifier/reward.json").read_text())
    details = {}
    if (trial / "verifier/details.json").exists():
        details = json.loads((trial / "verifier/details.json").read_text())
    own = {
        (f["year"], f["kind"]): f["value"]
        for f in details.get("figures", [])
        if f["key"] == "result" and "also_of" not in f and f.get("own", True)
    }
    also = [
        f for f in details.get("figures", []) if "also_of" in f and (f["year"], f["kind"]) in own
    ]
    agree = sum(
        abs(own[(f["year"], f["kind"])] - f["value"]) <= max(1, 0.0005 * abs(f["value"]))
        for f in also
    )
    u = result.get("usage") or {}
    fresh, write, read, out = (
        u.get(k, 0)
        for k in (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "output_tokens",
        )
    )
    return {
        "bfs": meta["bfs_id"],
        "commune": meta["commune"],
        "canton": meta["canton"],
        "variant": meta["variant"],
        "docs": meta["documents"],
        "minutes": round((result.get("duration_ms") or 0) / 60000, 1),
        "turns": result.get("num_turns"),
        "requests": len(requests),
        "long_requests": sum(r["long"] for r in requests),
        "max_prompt": max((r["prompt"] for r in requests), default=0),
        "input_tokens": fresh + write + read,
        "output_tokens": out,
        "usd": round(result.get("total_cost_usd") or 0, 4),
        "usd_base": round(
            (fresh * BASE[0] + write * BASE[1] + read * BASE[2] + out * BASE[3]) / 1e6, 4
        ),
        "rows": reward.get("rows", 0),
        "gaps": reward.get("gaps", 0),
        "figures": reward.get("figures", 0),
        "g_line": reward.get("g_line", 0),
        "g_page": reward.get("g_page", 0),
        "g_number": reward.get("g_number", 0),
        "g_image": reward.get("g_image", 0),
        "g_none": reward.get("g_none", 0),
        "sums": f"{reward.get('sums_ok', 0)}/{reward.get('sums', 0)}",
        "problems": reward.get("problems"),
        "also": f"{agree}/{len(also)}",
        "tools": dict(tools.most_common()),
        "stop": result.get("subtype") or "no result",
    }


def main() -> None:
    job = Path(sys.argv[1])
    rows = sorted(
        (trial_row(t) for t in job.iterdir() if (t / "config.json").exists() and t.is_dir()),
        key=lambda r: r["docs"],
    )
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    cols = [
        "commune",
        "canton",
        "docs",
        "minutes",
        "requests",
        "long_requests",
        "max_prompt",
        "usd",
        "usd_base",
        "rows",
        "gaps",
        "figures",
        "g_line",
        "g_page",
        "g_number",
        "g_image",
        "g_none",
        "sums",
        "also",
        "problems",
        "stop",
    ]
    print("\t".join(cols))
    for r in rows:
        print("\t".join(str(r[c]) for c in cols))
    total = sum(r["usd"] for r in rows)
    figures = sum(r["figures"] for r in rows)
    print(
        f"total USD {total:.2f} for {len(rows)} communes, {sum(r['rows'] for r in rows)} rows, {figures} figures; {total / max(figures, 1) * 100:.3f} cents per figure"
    )


if __name__ == "__main__":
    main()
