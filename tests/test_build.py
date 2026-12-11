import datetime as dt
import json
import sqlite3

import pytest

from opencommune import build, release
from opencommune.classify.store import Store
from opencommune.config import settings
from opencommune.crawl import access
from opencommune.db import _make_engine, init_db
from opencommune.register import Publication, RegisterEntry

REGISTER = [
    RegisterEntry(
        bfs_id=1,
        name="Alpha",
        canton="BE",
        status="blocked_robots",
        website="https://www.alpha.example",
        publications=[
            Publication(
                body="assembly",
                kind="minutes",
                status="blocked_robots",
                listing_url="https://www.alpha.example/protokolle",
                obstacle="robots.txt disallows the minutes listing",
            )
        ],
    ),
    # Two communes on one host: an observation there belongs to neither.
    RegisterEntry(bfs_id=2, name="Beta", canton="ZH", website="https://shared.example/beta"),
    RegisterEntry(bfs_id=3, name="Gamma", canton="ZH", website="https://shared.example/gamma"),
]
# cls-2, up to 150 pages a file, and the run after it, up to 500
CLS2, NEW = "classify-65e415a748e2", "classify-d0b43fe410ec"
SAMPLED, UNREADABLE, EXPIRED, PENDING, BUDGET = ("a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64)
ANSWER = {
    "document_kind": "meeting_booklet",
    "sections": [
        {"type": "minutes", "first_page": 1, "last_page": 10},
        {"type": "budget", "first_page": 60, "last_page": 70},
    ],
    "title": "Gemeindeversammlung  vom 28. November 2024,\n Anträge von [name]",
    "body_name": "Gemeindeversammlung Alpha",
    "body_kind": "citizens_assembly",
    "years": [2024, 2025],
    "date": "2024-11-28",
    "languages": ["de"],
    "personal_data": "yes",
}


def corpus(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    settings.ensure_dirs()
    monkeypatch.setattr(build, "load_register", lambda: REGISTER)
    monkeypatch.setattr(build, "load_communes", lambda: [])
    main = tmp_path / "opencommune.db"
    engine = _make_engine(f"sqlite:///{main}")
    init_db(engine)
    engine.dispose()
    with sqlite3.connect(main) as db:
        db.execute(
            "INSERT INTO communes (bfs_id, name, canton, language, website) "
            "VALUES (1, 'Alpha', 'BE', 'de', 'https://www.alpha.example')"
        )
        for sha in (SAMPLED, UNREADABLE, EXPIRED, PENDING, BUDGET):
            db.execute(
                "INSERT INTO pdf_catalog (sha256, commune_bfs_id, commune_name, canton, body, "
                "source_date, date_precision, title, source_url, provenance, indexed_at) "
                "VALUES (?, 1, 'Alpha', 'BE', 'assembly', '2024-12-01', 'day', 'Protokoll 2024', "
                "'https://www.alpha.example/x.pdf', 'html_links', '2026-01-01')",
                (sha,),
            )
            db.execute(
                "INSERT INTO pdf_catalog_communes VALUES (?, 1, 'https://www.alpha.example/x.pdf')",
                (sha,),
            )
        # the same file linked by a register commune that is not configured
        db.execute(
            "INSERT INTO pdf_catalog_communes VALUES (?, 2, 'https://shared.example/beta/x.pdf')",
            (SAMPLED,),
        )
    lines = [
        {"sha256": SAMPLED, "fetched_at": "2026-02-03T10:00:00+00:00"},
        {"sha256": SAMPLED, "fetched_at": "2026-01-05T10:00:00+00:00"},
        *(
            {"sha256": s, "fetched_at": "2026-01-01T00:00:00+00:00"}
            for s in (UNREADABLE, EXPIRED, PENDING, BUDGET)
        ),
    ]
    (settings.raw_dir / "urls.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    with Store(tmp_path / "process.db") as store, store.transaction():
        version = CLS2
        store.add_answer(
            SAMPLED, version, "cls-2", ANSWER, {}, model="m", pages=200, pages_sent=150
        )
        store.add_failure(UNREADABLE, version, "cls-2", "request", "unreadable")
        budget = {
            **ANSWER,
            "title": None,
            "body_name": " ",
            "date": None,
            "years": [2026],
            "personal_data": "no",
            "sections": [{"type": "budget", "first_page": 1, "last_page": 9}],
        }
        store.add_answer(BUDGET, version, "cls-2", budget, {}, model="m", pages=9, pages_sent=9)
        store.add_failure(EXPIRED, version, "cls-2", "request", "batch_expired")
    return main, tmp_path / "process.db"


def test_build_writes_the_serving_database_from_scratch(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)
    access.record("https://alpha.example/protokolle?page=2", "restricted")
    access.record("https://alpha.example/files/private-name.pdf", "rate_limited")
    access.record("https://shared.example/beta/files", "restricted")
    serving = tmp_path / "serving.db"
    baseline = release.Release("2026.01.02", "2026-01-02", 1, 9, 1, 9, 0, "cls", None, None)
    release._append(settings.releases_file, baseline)
    monkeypatch.setattr(release, "code_commit", lambda: "abc")

    counts = build.run(serving, main, process)
    assert counts == {
        "communes": 3,
        "runs": 1,
        "documents": 2,
        "document_years": 3,
        "document_communes": 3,
        "sections": 3,
        "register": 3,
        "register_publications": 1,
        "access_observations": 1,
        "releases": 1,
        "downloads": 2,
        "finance_values": 0,
        "finance_years": 0,
        "commune_briefs": 0,
    }
    assert build.run(serving, main, process) == counts  # a rebuild replaces, never appends
    assert not (tmp_path / "serving.db.tmp").exists()

    db = sqlite3.connect(serving)
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    # only classified files are listed
    assert {r[0] for r in db.execute("SELECT sha256 FROM documents")} == {SAMPLED, BUDGET}
    row = db.execute(
        "SELECT title, body_name, first_seen, listing_date, page_count, run_id, kind, body_kind, "
        "date, years, year, languages, personal_data, pages_seen FROM documents WHERE sha256 = ?",
        (SAMPLED,),
    ).fetchone()
    assert row == (
        "Gemeindeversammlung vom 28. November 2024, Anträge von [name]",
        "Gemeindeversammlung Alpha",
        "2026-01-05",
        "2024-12-01",
        200,
        CLS2,
        "meeting_booklet",
        "citizens_assembly",
        "2024-11-28",
        "2024,2025",
        2024,
        "de",
        1,
        150,
    )
    # no date: the one year the classifier read; no title or a blank body: NULL
    assert db.execute(
        "SELECT title, body_name, date, year, personal_data FROM documents WHERE sha256 = ?",
        (BUDGET,),
    ).fetchone() == (None, None, None, 2026, 0)

    # the title index: three or more characters of the title or the body, diacritics ignored
    def titled(query):
        return db.execute(
            "SELECT d.sha256 FROM documents_fts f JOIN documents d ON d.rowid = f.rowid "
            "WHERE documents_fts MATCH ?",
            (query,),
        ).fetchall()

    assert titled("antrage") == titled("VERSAMMLUNG ALPHA") == [(SAMPLED,)]
    assert titled("budget") == []
    db.execute("INSERT INTO documents_fts (documents_fts, rank) VALUES ('integrity-check', 1)")
    # the first 50 pages were all shown; pages 60 to 70 lie where only some were
    assert db.execute(
        "SELECT type, family, first_page, last_page, partly_unseen FROM sections "
        "WHERE sha256 = ? ORDER BY position",
        (SAMPLED,),
    ).fetchall() == [("minutes", "deliberation", 1, 10, 0), ("budget", "money", 60, 70, 1)]
    for version in build.CLASSIFICATIONS:
        assert set(build.FAMILIES) == set(
            json.loads((build.records.PROMPTS / version / "schema.json").read_text())["properties"][
                "sections"
            ]["items"]["properties"]["type"]["enum"]
        )
    assert db.execute(
        "SELECT c.name FROM document_communes d JOIN communes c USING (bfs_id) "
        "WHERE d.sha256 = ? ORDER BY c.name",
        (SAMPLED,),
    ).fetchall() == [("Alpha",), ("Beta",)]
    # every commune of the register has a row, also one without documents
    assert db.execute("SELECT name FROM communes WHERE bfs_id = 3").fetchone() == ("Gamma",)
    run_id, settings_json, note, documents = db.execute(
        "SELECT id, settings, note, documents FROM runs"
    ).fetchone()
    assert run_id == CLS2 and documents == 2
    assert json.loads(settings_json)["max_pages"] == 150
    assert "more than 150 pages" in note and "the first 50" in note
    status, note = db.execute("SELECT status, note FROM register WHERE bfs_id = 1").fetchone()
    assert status == "blocked_robots" and "robots.txt" in note
    # one row per website: the latest check's status, the restriction kept, no document address
    row = db.execute(
        "SELECT bfs_id, source_url, status, restricted_at IS NOT NULL FROM access_observations"
    ).fetchone()
    assert row == (1, "https://alpha.example/", "rate_limited", 1)
    # the ledger as it stands, every file by the day of its first download, and the code
    assert db.execute("SELECT * FROM releases").fetchall() == [
        ("2026.01.02", "2026-01-02", 1, 9, 1, 9, 0, "cls", None, None)
    ]
    assert db.execute("SELECT * FROM downloads").fetchall() == [
        ("2026-01-01", 4),
        ("2026-01-05", 1),
    ]
    built = dict(db.execute("SELECT key, value FROM build"))
    assert built["git_commit"] == "abc" and built["built_at"].startswith("20")
    db.close()


def test_a_date_or_year_after_the_build_day_is_left_out(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)
    misread = {**ANSWER, "date": "2204-10-25", "years": [2024, 2204]}
    with Store(process) as store, store.transaction():
        store.add_answer(PENDING, CLS2, "cls-2", misread, {}, model="m", pages=2, pages_sent=2)
    with sqlite3.connect(main) as db:
        db.execute("UPDATE pdf_catalog SET source_date = '2999-01-01' WHERE sha256 = ?", (PENDING,))
    serving = tmp_path / "serving.db"

    build.run(serving, main, process)

    db = sqlite3.connect(serving)
    # the date, the year 2204 and the listing date are left out; the one year left counts
    assert db.execute(
        "SELECT date, years, year, listing_date FROM documents WHERE sha256 = ?", (PENDING,)
    ).fetchone() == (None, "2024", 2024, None)


NEXT_YEAR = dt.date.today().year + 1


@pytest.mark.parametrize(
    ("date", "years", "year"),
    [
        ("2024-09-17", [2025], 2025),  # a budget counts for its financial year, not its adoption
        ("2025-04-02", [2024], 2024),  # and accounts for the year they close
        (f"{NEXT_YEAR - 1}-11-20", [NEXT_YEAR], NEXT_YEAR),  # next year's budget, out this autumn
        ("2024-11-28", [2025, 2024], 2024),  # several years: the year of the date
        ("2019-10-01", [2021, 2020, 2022], 2020),  # a financial plan: the first of its years
        ("2024-05-02", [], 2024),  # no year read: the year of the date
    ],
)
def test_the_year_is_the_one_the_document_is_about(tmp_path, monkeypatch, date, years, year):
    main, process = corpus(tmp_path, monkeypatch)
    budget = {**ANSWER, "date": date, "years": years}
    with Store(process) as store, store.transaction():
        store.add_answer(PENDING, CLS2, "cls-2", budget, {}, model="m", pages=2, pages_sent=2)

    build.run(tmp_path / "serving.db", main, process)

    db = sqlite3.connect(tmp_path / "serving.db")
    assert db.execute(
        "SELECT date, year FROM documents WHERE sha256 = ?", (PENDING,)
    ).fetchone() == (date, year)
    # the year filter finds the document under every year it is about
    assert [
        y for (y,) in db.execute("SELECT year FROM document_years WHERE sha256 = ?", (PENDING,))
    ] == sorted(years or [year])


def test_each_page_counts_once_for_the_first_section_that_covers_it(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)
    overlapping = {
        **ANSWER,
        "sections": [
            {"type": "proposal", "first_page": 1, "last_page": 31},
            {"type": "decisions", "first_page": 31, "last_page": 32},
            {"type": "notice", "first_page": 30, "last_page": 40},
        ],
    }
    with Store(process) as store, store.transaction():
        store.add_answer(
            PENDING,
            CLS2,
            "cls-2",
            overlapping,
            {},
            model="m",
            pages=33,
            pages_sent=33,
        )
    serving = tmp_path / "serving.db"

    build.run(serving, main, process)

    db = sqlite3.connect(serving)
    # page 31 belongs to the proposal; the notice keeps only page 33, the last page of the file
    assert db.execute(
        "SELECT type, pages FROM sections WHERE sha256 = ? ORDER BY position", (PENDING,)
    ).fetchall() == [("proposal", 31), ("decisions", 1), ("notice", 1)]
    assert db.execute(
        "SELECT pages FROM sections WHERE sha256 = ? ORDER BY position", (SAMPLED,)
    ).fetchall() == [(10,), (11,)]


def test_a_file_takes_its_fields_from_the_newest_run_that_read_it(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)
    # SAMPLED, now 600 pages, read again up to 500; PENDING read by the new run only; BUDGET by
    # cls-2 only
    again = {
        **ANSWER,
        "years": [2024],
        "sections": [
            {"type": "invitation_agenda", "first_page": 1, "last_page": 1, "date": "2024-11-28"},
            {"type": "minutes", "first_page": 2, "last_page": 160, "date": "2024-11-28"},
        ],
    }
    dated = {
        **ANSWER,
        "sections": [
            {"type": "minutes", "first_page": 1, "last_page": 1, "date": "2204-11-28"},
            {
                "type": "invitation_agenda",
                "first_page": 2,
                "last_page": 2,
                "date": f"{NEXT_YEAR}-01-15",
            },
        ],
    }
    with Store(process) as store, store.transaction():
        store.add_answer(SAMPLED, NEW, "delta", again, {}, model="m2", pages=600, pages_sent=500)
        store.add_answer(PENDING, NEW, "delta", dated, {}, model="m2", pages=2, pages_sent=2)
    serving = tmp_path / "serving.db"

    build.run(serving, main, process)

    db = sqlite3.connect(serving)
    assert dict(db.execute("SELECT sha256, run_id FROM documents")) == {
        SAMPLED: NEW,
        PENDING: NEW,
        BUDGET: CLS2,
    }
    assert db.execute(
        "SELECT years, page_count, pages_seen FROM documents WHERE sha256 = ?", (SAMPLED,)
    ).fetchone() == ("2024", 600, 500)

    def sections(sha):
        return db.execute(
            "SELECT type, first_page, last_page, date, partly_unseen FROM sections "
            "WHERE sha256 = ? ORDER BY position",
            (sha,),
        ).fetchall()

    # the first 166 of 500 pages were all shown, where cls-2 showed only 50
    assert sections(SAMPLED) == [
        ("invitation_agenda", 1, 1, "2024-11-28", 0),
        ("minutes", 2, 160, "2024-11-28", 0),
    ]
    # a meeting next year is kept, a later one is misread; cls-2 did not ask for a date
    assert [d for *_, d, _ in sections(PENDING)] == [None, f"{NEXT_YEAR}-01-15"]
    assert [d for *_, d, _ in sections(BUDGET)] == [None]
    runs = {
        run_id: (model, json.loads(settings_json)["max_pages"], documents)
        for run_id, model, settings_json, documents in db.execute(
            "SELECT id, model, settings, documents FROM runs"
        )
    }
    assert runs == {NEW: ("m2", 500, 2), CLS2: ("m", 150, 1)}


def add_finance(
    process,
    rows,
    problems=0,
    task="1-2025_2029",
    job="lu-test",
    span=(2025, 2029),
    finished="2026-12-03T13:00:00Z",
    gaps=((2025, "accounts", "unreadable"),),
):
    """Finance figures in the processing database, as `opencommune finance import` writes them."""
    from opencommune.finance import store as finance_store

    with closing_db(finance_store.connect(process)) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO finance_tasks VALUES "
            "(?, ?, 1, ?, ?, 'finance-deep-0123456789ab', 'sonnet', 'tractanda-fin:12', "
            "'abc', ?, ?, '2026-12-03T16:00:00+00:00')",
            (job, task, *span, problems, finished),
        )
        for sha, year, kind, scope, key, version, own, h, unit, printed in rows:
            db.execute(
                "INSERT INTO finance_figures VALUES "
                "(?, ?, 1, ?, ?, ?, ?, ?, ?, 3, ?, ?, ?, 'label', 'HRM2', ?, 'as_printed', 'line')",
                (job, task, year, kind, scope, key, version, sha, h, unit, printed, own),
            )
        for year, kind, reason in gaps:
            db.execute(
                "INSERT INTO finance_gaps VALUES (?, ?, 1, ?, ?, ?, 'scan')",
                (job, task, year, kind, reason),
            )


def closing_db(db):
    from contextlib import closing

    return closing(db)


def test_build_chooses_one_finance_figure_per_key(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)
    add_finance(
        process,
        [
            # the same result, exact in one document and in thousands in another
            (SAMPLED, 2026, "budget", "total", "result", "", 1, -46590000, 1000, "-466"),
            (BUDGET, 2026, "budget", "total", "result", "", 1, -46589920, 1, "-465'899.20"),
            # the year's own document before a comparison column
            (BUDGET, 2026, "budget", "total", "invest_net", "", 0, 30000000, 1, "300'000"),
            (SAMPLED, 2026, "budget", "total", "invest_net", "", 1, 31000000, 1, "310'000"),
            # versions: the adopted budget before the proposal
            (SAMPLED, 2026, "budget", "total", "expense", "proposed", 1, 990000000, 1, "9'900'000"),
            (BUDGET, 2026, "budget", "total", "expense", "adopted", 1, 995000000, 1, "9'950'000"),
            # the general budget's result; an unknown scope is left out
            (BUDGET, 2026, "budget", "general", "result", "", 1, -12000000, 1, "-120'000"),
            (BUDGET, 2026, "budget", "unknown", "revenue", "", 1, 1, 1, "0.01"),
        ],
    )
    serving = tmp_path / "serving.db"
    counts = build.run(serving, main, process)
    assert counts["finance_values"] == 4
    with sqlite3.connect(serving) as db:
        values = {
            key: (h, printed)
            for key, h, printed in db.execute("SELECT key, hundredths, printed FROM finance_values")
        }
        assert values == {
            "result": (-46589920, "-465'899.20"),
            "invest_net": (31000000, "310'000"),
            "expense": (995000000, "9'950'000"),
            "result_general": (-12000000, "-120'000"),
        }
        assert db.execute(
            "SELECT year, kind, status FROM finance_years ORDER BY kind"
        ).fetchall() == [
            (2025, "accounts", "unreadable"),
            (2026, "budget", "figures"),
        ]
        assert db.execute(
            "SELECT id, stage, documents FROM runs WHERE stage = 'finance'"
        ).fetchall() == [("finance-deep-0123456789ab", "finance", 2)]


def test_build_takes_each_year_from_the_newest_task_covering_it(tmp_path, monkeypatch):
    main, process = corpus(tmp_path, monkeypatch)

    def result(year, kind, francs):
        return (SAMPLED, year, kind, "total", "result", "", 1, francs * 100, 1, str(francs))

    first = {"job": "lu-a", "finished": "2026-12-01T10:00:00Z", "gaps": ()}
    add_finance(
        process, [result(2023, "accounts", 100)], task="1-2020_2024", span=(2020, 2024), **first
    )
    add_finance(
        process,
        [result(2025, "accounts", 200), result(2026, "budget", 300)],
        task="1-2025_2029",
        **first,
    )
    # one window run again replaces that window only, all of it
    add_finance(
        process,
        [result(2025, "accounts", 210)],
        job="lu-b",
        finished="2026-12-03T10:00:00Z",
        gaps=(),
    )
    # a newer task with problems left: its years stay empty, the older task does not stand in
    add_finance(
        process,
        [result(2023, "accounts", 999)],
        problems=1,
        task="1-2020_2024",
        span=(2020, 2024),
        job="lu-c",
        finished="2026-12-04T10:00:00Z",
        gaps=(),
    )
    # a newer task check-rows never ran on (the agent stopped) is no reading: lu-b stays
    add_finance(process, [], problems=None, job="lu-d", finished="2026-12-05T10:00:00Z", gaps=())
    build.run(tmp_path / "serving.db", main, process)
    with sqlite3.connect(tmp_path / "serving.db") as db:
        assert db.execute("SELECT year, kind, hundredths FROM finance_values").fetchall() == [
            (2025, "accounts", 21000)
        ]
