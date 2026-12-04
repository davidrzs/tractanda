"""Import of Harbor finance jobs into the processing database (opencommune.finance.store)."""

import json

from opencommune.finance import store

SHA = "a" * 64


def make_job(tmp_path, rows, problems=(), name="lu-test"):
    """A Harbor job with one trial of commune 1024, window 2020-2024."""
    task = tmp_path / "tasks" / name / "1024-2020_2024"
    task.mkdir(parents=True)
    (task / "task.toml").write_text('[metadata]\nbfs_id = 1024\ncommune = "Emmen-2020_2024"\n')
    trial = tmp_path / "jobs" / name / "1024-2020_2024__abc"
    meta = trial / "artifacts/workspace/.meta"
    meta.mkdir(parents=True)
    (trial / "verifier").mkdir()
    (trial / "config.json").write_text(
        json.dumps(
            {
                "task": {"path": str(task)},
                "agent": {"model_name": "anthropic/claude-sonnet-5-5"},
            }
        )
    )
    (trial / "result.json").write_text(json.dumps({"finished_at": "2026-12-03T13:00:00Z"}))
    (meta / "docs.json").write_text(json.dumps([{"id": "d01", "sha256": SHA}]))
    (meta / "run.json").write_text(
        json.dumps({"prompt_version": "finance-deep-0123456789ab", "git_commit": "abc"})
    )
    (meta / "years.json").write_text(json.dumps({"from": 2020, "to": 2024}))
    (trial / "artifacts/workspace/rows.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n"
    )
    (trial / "verifier/details.json").write_text(
        json.dumps(
            {
                "figures": [
                    {
                        "year": 2023,
                        "kind": "accounts",
                        "doc": "d01",
                        "key": "result",
                        "scope": "total",
                        "grounding": "line",
                    }
                ],
                "problems": list(problems),
            }
        )
    )
    return tmp_path / "jobs" / name


ROWS = [
    {
        "year": 2023,
        "kind": "accounts",
        "doc": "d01",
        "std": "HRM2",
        "unit": 1,
        "sign": "inverted",
        "sign_evidence": "(-Gewinn, +Verlust)",
        "fig": {
            "result": [9114873.45, 21, "-9'114'873.45", "Jahresergebnis (-Gewinn, +Verlust)"],
            "tax_rate": [1.65, 4, "1.65", "Steuereinheiten"],
        },
        "note": "inverted template",
    },
    {"year": 2022, "kind": "budget", "gap": "unreadable", "note": "scan"},
]


def test_import_copies_figures_gaps_notes_and_the_task(tmp_path):
    job = make_job(tmp_path, ROWS)
    db = store.connect(tmp_path / "process.db")
    result = store.import_job(db, job, "2026-12-03T16:00:00+00:00")
    assert result == store.Imported(tasks=1, figures=2, gaps=1, unchecked=0)
    task = db.execute(
        "SELECT bfs_id, year_from, year_to, prompt_version, model, problems FROM finance_tasks"
    ).fetchone()
    assert task == (1024, 2020, 2024, "finance-deep-0123456789ab", "anthropic/claude-sonnet-5-5", 0)
    figures = dict(
        db.execute("SELECT key, hundredths FROM finance_figures WHERE sha256 = ?", (SHA,))
    )
    assert figures == {"result": 911487345, "tax_rate": 165}
    assert db.execute(
        "SELECT grounding, sign, own FROM finance_figures WHERE key = 'result'"
    ).fetchone() == ("line", "inverted", 1)
    assert db.execute("SELECT reason FROM finance_gaps").fetchone() == ("unreadable",)
    assert db.execute("SELECT note FROM finance_notes").fetchone() == ("inverted template",)


def test_import_again_replaces_the_job(tmp_path):
    job = make_job(tmp_path, ROWS)
    db = store.connect(tmp_path / "process.db")
    store.import_job(db, job, "2026-12-03T16:00:00+00:00")
    store.import_job(db, job, "2026-12-03T17:00:00+00:00")
    assert db.execute("SELECT count(*) FROM finance_figures").fetchone() == (2,)
    assert db.execute("SELECT count(*) FROM finance_tasks").fetchone() == (1,)


def test_tasks_with_problems_are_counted(tmp_path):
    job = make_job(tmp_path, ROWS, problems=["2023 accounts: uncovered"])
    db = store.connect(tmp_path / "process.db")
    assert store.import_job(db, job, "2026-12-03T16:00:00+00:00").unchecked == 1
    assert db.execute("SELECT problems FROM finance_tasks").fetchone() == (1,)


def test_hundredths_keep_centimes_exactly():
    assert store.hundredths(0.1 + 0.2) == 30
    assert store.hundredths(-1550989.35) == -155098935
    assert store.hundredths("x") is None
