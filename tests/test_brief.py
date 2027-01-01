"""Tests for commune overview briefs: prompt record, context, validator, store and build."""

from __future__ import annotations

import json
import sqlite3
from importlib.resources import files
from pathlib import Path

import pytest

from tractanda import fulltext
from tractanda.brief import build as brief_build
from tractanda.brief import context, record, store, translate


def _make_dbs(tmp_path: Path) -> tuple[Path, Path, Path]:
    serving = tmp_path / "serving.db"
    ft = tmp_path / "fulltext.db"
    proc = tmp_path / "process.db"

    with sqlite3.connect(serving) as db:
        db.executescript(files("tractanda").joinpath("serving.sql").read_text())
        db.execute(
            "INSERT INTO communes VALUES (2472, 'Büren', 'SO', 'de', 'https://bueren.ch', NULL, NULL, 47.45, 7.67)"
        )
        db.execute("INSERT INTO runs VALUES ('classify-a', 'classification', 'm', '{}', 'note', 1)")
        db.execute(
            """
            INSERT INTO documents (sha256, title, body_name, first_seen, listing_date, page_count,
              run_id, kind, body_kind, date, years, year, languages, personal_data, pages_seen)
            VALUES ('aaaa', 'Budget 2027', 'Gemeinderat', '2026-11-01', '2026-11-01', 10,
              'classify-a', 'standalone', 'executive', '2026-11-01', '2027', 2027, 'de', 0, 10)
            """
        )
        db.execute("INSERT INTO document_communes VALUES ('aaaa', 2472, 'https://bueren.ch/b.pdf')")
        db.execute("INSERT INTO sections VALUES ('aaaa', 1, 'budget', 'money', 1, 10, NULL, 0, 10)")

    with sqlite3.connect(ft) as db:
        db.executescript(fulltext.SCHEMA)
        db.execute("INSERT INTO pages VALUES (1, 'aaaa', 4, 'layer', 't1')")
        db.execute(
            "INSERT INTO page_fts (rowid, text) VALUES (1, "
            "'Der Gemeinderat beantragt die Erhöhung des Steuerfusses von 125 auf 129 Prozent. "
            "Budget 2027 Aufwandüberschuss CHF 140250.')"
        )
        db.execute("INSERT INTO pages VALUES (2, 'aaaa', 7, 'layer', 't1')")
        db.execute(
            "INSERT INTO page_fts (rowid, text) VALUES (2, "
            "'Beschluss und Antrag: Gesamtaufwand CHF 5742470, Gesamtertrag CHF 5602220.')"
        )

    return serving, ft, proc


def test_default_prompt_record_matches_its_hash() -> None:
    rec = record.load()
    assert rec.version == record.DEFAULT_VERSION
    assert rec.settings.store is False
    assert rec.schema["additionalProperties"] is False
    assert "cards" in rec.schema["properties"]
    assert "questions" in rec.schema["properties"]


def test_gather_validate_store_and_build(tmp_path: Path) -> None:
    serving, ft, proc = _make_dbs(tmp_path)
    rec = record.load()

    with sqlite3.connect(f"file:{serving}?mode=ro", uri=True) as con:
        con.execute(f"ATTACH DATABASE 'file:{ft}?mode=ro' AS ft")
        ctx = context.gather(con, 2472, rec.settings)

    assert ctx is not None
    assert ctx.language == "de"
    assert len(ctx.slices) == 1
    assert ctx.slices[0].tag == "D1"
    assert [p for p, _ in ctx.slices[0].pages] == [4, 7]

    good = {
        "language": "de",
        "cards": [
            {
                "status": "Steuerfuss",
                "tone": "alert",
                "metric": "129 %",
                "title": "Steuerfuss steigt",
                "text": "Der Gemeinderat beantragt eine Erhöhung von 125 auf 129 Prozent.",
                "doc": "D1",
                "page": 4,
                "citation_label": "Budget 2027, S. 4",
            }
        ],
        "questions": [
            {
                "question": "Warum steigt der Steuerfuss 2027 auf 129 Prozent?",
                "answer": "Das Budget 2027 weist einen Aufwandüberschuss von CHF 140'250 aus.",
                "doc": "D1",
                "page": 4,
                "citation_label": "Budget 2027, S. 4",
            }
        ],
    }
    payload, errors = context.validate(good, ctx)
    assert errors == []
    assert payload["cards"][0]["sha256"] == "aaaa"
    assert payload["cards"][0]["citation_label"] == "Budget 2027, S. 4"
    assert payload["questions"][0]["sha256"] == "aaaa"
    assert payload["questions"][0]["citation_label"] == "Budget 2027, S. 4"

    # Bad page, bad doc tag, and redaction leak are rejected
    bad = {
        "language": "de",
        "cards": [
            {
                "status": "Steuerfuss",
                "tone": "alert",
                "metric": "129 %",
                "title": "Test",
                "text": "Antrag von ［name］.",  # noqa: RUF001
                "doc": "D1",
                "page": 4,
                "citation_label": "Budget 2027, S. 4",
            },
            {
                "status": "Budget",
                "tone": "neutral",
                "metric": "CHF 1",
                "title": "Falsche Seite",
                "text": "Irgendetwas.",
                "doc": "D1",
                "page": 99,
                "citation_label": "Budget 2027, S. 99",
            },
        ],
        "questions": [
            {
                "question": "Frage?",
                "answer": "Antwort.",
                "doc": "D9",
                "page": 4,
                "citation_label": "Unbekannt",
            }
        ],
    }
    _, bad_errors = context.validate(bad, ctx)
    assert len(bad_errors) == 3

    with store.connect(proc) as proc_db:
        store.save(
            proc_db,
            bfs_id=2472,
            prompt_version=rec.version,
            model=rec.settings.model,
            docs_fingerprint=ctx.docs_fingerprint,
            language="de",
            payload=payload,
            errors=[],
            prompt_tokens=100,
            completion_tokens=50,
            elapsed_s=1.2,
            created_at="2026-12-11T10:00:00Z",
        )
        assert store.existing_fingerprints(proc_db, rec.version) == {
            2472: (ctx.docs_fingerprint, True)
        }

    with sqlite3.connect(serving) as db:
        brief_build.write(db, proc)
        row = db.execute(
            "SELECT bfs_id, language, payload, run_id FROM commune_briefs WHERE bfs_id = 2472"
        ).fetchone()
        run_row = db.execute(
            "SELECT stage, model, documents FROM runs WHERE id = ?", (rec.version,)
        ).fetchone()

    assert row is not None
    assert row[0] == 2472
    assert row[1] == "de"
    assert json.loads(row[2])["cards"][0]["metric"] == "129 %"
    assert row[3] == rec.version
    assert run_row == ("brief", rec.settings.model, 1)


def test_build_drops_brief_referencing_missing_document(tmp_path: Path) -> None:
    serving, _ft, proc = _make_dbs(tmp_path)
    rec = record.load()
    stale = {
        "cards": [
            {
                "status": "Steuerfuss",
                "tone": "neutral",
                "metric": "129 %",
                "title": "Alt",
                "text": "Verweist auf fehlendes Dokument.",
                "sha256": "missing-sha",
                "page": 1,
                "citation_label": "Alt, S. 1",
            }
        ],
        "questions": [],
    }
    with store.connect(proc) as proc_db:
        store.save(
            proc_db,
            bfs_id=2472,
            prompt_version=rec.version,
            model=rec.settings.model,
            docs_fingerprint="fp",
            language="de",
            payload=stale,
            errors=[],
            prompt_tokens=10,
            completion_tokens=10,
            elapsed_s=0.5,
            created_at="2026-12-11T10:00:00Z",
        )

    with sqlite3.connect(serving) as db:
        brief_build.write(db, proc)
        assert db.execute("SELECT count(*) FROM commune_briefs").fetchone()[0] == 0


def test_require_committed_rejects_untracked_record(tmp_path: Path) -> None:
    rec = record.load()
    fake = record.PromptRecord(
        version=rec.version,
        folder=tmp_path,
        prompt=rec.prompt,
        schema=rec.schema,
        settings=rec.settings,
    )
    for name in record.PARTS:
        (tmp_path / name).write_text("x")
    with pytest.raises(ValueError, match="not committed"):
        record.require_committed(fake)


def test_default_translate_prompt_record_matches_its_hash() -> None:
    rec = translate.load()
    assert rec.version == translate.DEFAULT_VERSION
    assert rec.settings.store is False
    assert rec.schema["additionalProperties"] is False
    assert "translations" in rec.schema["properties"]


def test_translate_validate_store_and_build(tmp_path: Path) -> None:
    serving, _ft, proc = _make_dbs(tmp_path)
    orig_rec = record.load()
    tr_rec = translate.load()
    orig_payload = {
        "cards": [
            {
                "status": "Steuerfuss",
                "tone": "alert",
                "metric": "129 %",
                "title": "Steuerfuss steigt",
                "text": "Der Gemeinderat beantragt eine Erhöhung von 125 auf 129 Prozent.",
                "sha256": "aaaa",
                "page": 4,
                "citation_label": "Budget 2027, S. 4",
            }
        ],
        "questions": [
            {
                "question": "Warum steigt der Steuerfuss 2027 auf 129 Prozent?",
                "answer": "Das Budget 2027 weist einen Aufwandüberschuss von CHF 140'250 aus.",
                "sha256": "aaaa",
                "page": 4,
                "citation_label": "Budget 2027, S. 4",
            }
        ],
    }
    orig_json = json.dumps(orig_payload, ensure_ascii=False)
    src_hash = translate.payload_hash(orig_json)
    with store.connect(proc) as proc_db:
        store.save(
            proc_db,
            bfs_id=2472,
            prompt_version=orig_rec.version,
            model=orig_rec.settings.model,
            docs_fingerprint="fp1",
            language="de",
            payload=orig_payload,
            errors=[],
            prompt_tokens=100,
            completion_tokens=50,
            elapsed_s=1.0,
            created_at="2026-12-11T10:00:00Z",
        )

    sources = translate.load_source_briefs(serving, proc)
    assert len(sources) == 1
    src = sources[0]
    assert src.language == "de"
    assert src.targets == ("fr", "it", "en")
    assert src.source_hash == src_hash

    parsed = {
        "translations": [
            {
                "language": "fr",
                "cards": [
                    {
                        "status": "Taux d'imposition",
                        "metric": "129 %",
                        "title": "Hausse du taux",
                        "text": "Le conseil communal propose de relever le taux de 125 à 129 %.",
                    }
                ],
                "questions": [
                    {
                        "question": "Pourquoi le taux d'imposition passe-t-il à 129 % en 2027 ?",
                        "answer": "Le budget 2027 prévoit un déficit de CHF 140'250.",
                    }
                ],
            },
            {
                "language": "it",
                "cards": [
                    {
                        "status": "Moltiplicatore",
                        "metric": "129 %",
                        "title": "Aumento del moltiplicatore",
                        "text": "Il municipio propone un aumento dal 125 al 129 percento.",
                    }
                ],
                "questions": [
                    {
                        "question": "Perché il moltiplicatore sale al 129 % nel 2027?",
                        "answer": "Il preventivo 2027 mostra un disavanzo di CHF 140'250.",
                    }
                ],
            },
            {
                "language": "en",
                "cards": [
                    {
                        "status": "Tax rate",
                        "metric": "129%",
                        "title": "Tax rate rises",
                        "text": "The council proposes raising the rate from 125 to 129 percent.",
                    }
                ],
                "questions": [
                    {
                        "question": "Why is the 2027 tax rate rising to 129 percent?",
                        "answer": "The 2027 budget projects a deficit of CHF 140,250.",
                    }
                ],
            },
        ]
    }
    validated = translate.validate_translations(parsed, src)
    assert all(errs == [] for _, errs in validated.values())
    assert validated["fr"][0]["cards"][0]["sha256"] == "aaaa"
    assert validated["fr"][0]["cards"][0]["tone"] == "alert"
    assert validated["fr"][0]["cards"][0]["citation_label"] == "Budget 2027, p. 4"
    assert validated["it"][0]["cards"][0]["citation_label"] == "Budget 2027, pag. 4"
    assert validated["en"][0]["questions"][0]["citation_label"] == "Budget 2027, p. 4"

    # Bad translation (missing language + redaction leak) is caught per language
    bad = {
        "translations": [
            {
                "language": "en",
                "cards": [
                    {
                        "status": "Tax",
                        "metric": "129%",
                        "title": "Bad",
                        "text": "Proposed by ［name］.",  # noqa: RUF001
                    }
                ],
                "questions": [],
            }
        ]
    }
    bad_res = translate.validate_translations(bad, src)
    assert bad_res["fr"][1] == ["missing translation for fr"]
    assert len(bad_res["en"][1]) == 2

    with store.connect(proc) as proc_db:
        for lang, (payload, errs) in validated.items():
            store.save_translation(
                proc_db,
                bfs_id=2472,
                language=lang,
                prompt_version=tr_rec.version,
                source_run_id=orig_rec.version,
                source_hash=src_hash,
                model=tr_rec.settings.model,
                payload=payload,
                errors=errs,
                prompt_tokens=300,
                completion_tokens=600,
                elapsed_s=2.5,
                created_at="2027-01-01T18:00:00Z",
            )
        # Stale translation with outdated source_hash must be ignored by build
        store.save_translation(
            proc_db,
            bfs_id=2472,
            language="en",
            prompt_version="brief-tr-old",
            source_run_id=orig_rec.version,
            source_hash="outdated",
            model="old-model",
            payload=validated["en"][0],
            errors=[],
            prompt_tokens=1,
            completion_tokens=1,
            elapsed_s=0.1,
            created_at="2027-01-02T00:00:00Z",
        )

    with sqlite3.connect(serving) as db:
        brief_build.write(db, proc)
        rows = db.execute(
            "SELECT language, run_id FROM commune_briefs WHERE bfs_id = 2472 ORDER BY language"
        ).fetchall()
        tr_run = db.execute(
            "SELECT stage, model, documents FROM runs WHERE id = ?", (tr_rec.version,)
        ).fetchone()

    assert rows == [
        ("de", orig_rec.version),
        ("en", tr_rec.version),
        ("fr", tr_rec.version),
        ("it", tr_rec.version),
    ]
    assert tr_run == ("brief_translate", tr_rec.settings.model, 3)
