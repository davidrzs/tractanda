"""A serving database, a text.db and a privacy.db for the tests of the search scope, OCR, the
privacy check and the index. A has sections of four types; one document is a bulletin, one from a
private body, and D has neither a kind nor a body kind."""

import hashlib
import json
import sqlite3
from contextlib import closing
from importlib.resources import files

from opencommune.privacy import detect
from opencommune.privacy import store as privacy_store
from opencommune.text import store

A, BULLETIN, PRIVATE, D = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)
LONG = "Der Gemeinderat beantragt einen Kredit."

DOCUMENTS = [
    (A, 7, "meeting_booklet", "parliament"),
    (BULLETIN, 1, "bulletin", "commune"),
    (PRIVATE, 1, "standalone", "private"),
    (D, 1, None, None),
]
SECTIONS = [
    (A, 1, "budget", "money", 1, 2),
    (A, 2, "minutes", "deliberation", 3, 2),  # given in reverse; page 2 is in two
    (A, 3, "report", "information", 4, 4),  # not searched
    (A, 4, "proposal", "proposals", 6, 9),  # the document ends at page 7
    (BULLETIN, 1, "minutes", "deliberation", 1, 1),
    (PRIVATE, 1, "minutes", "deliberation", 1, 1),
    (D, 1, "decisions", "deliberation", 1, 1),
]
# Page 1 of A has a text layer and an OCR answer; page 7 has neither.
PAGES = [
    (A, 1, "layer:d", "Budget Zwischentext"),
    (A, 1, "ocr:q", "Crédit d'engagement pour la route"),
    (A, 2, "layer:d", "Der Gemeinde-\nrat beschliesst den Steuerfuss.\nGemeinde-\nRat"),
    (A, 3, "layer:d", " ".join("abcdefghijklmnopqrs")),  # 19 non-space characters
    (A, 4, "layer:d", LONG),
    (A, 5, "layer:d", LONG),
    (A, 6, "layer:d", "Antrag Tempo 30 auf der Hauptstrasse"),
    (BULLETIN, 1, "layer:d", LONG),
    (PRIVATE, 1, "layer:d", LONG),
    (D, 1, "layer:d", "Beschluss Nr. 123/2026"),  # 20 non-space characters
]


def serving_db(path, documents=DOCUMENTS, sections=SECTIONS):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(files("opencommune").joinpath("serving.sql").read_text())
        db.execute("INSERT INTO runs VALUES ('cls', 'classification', 'm', '{}', 'note', 4)")
        db.executemany(
            "INSERT INTO documents (sha256, first_seen, page_count, run_id, kind, body_kind, "
            "personal_data) VALUES (?, '2026-01-01', ?, 'cls', ?, ?, 0)",
            documents,
        )
        db.executemany(
            "INSERT INTO sections (sha256, position, type, family, first_page, last_page, "
            "partly_unseen, pages) VALUES (?, ?, ?, ?, ?, ?, 0, 0)",
            sections,
        )
        db.commit()
    return path


def text_db(path, pages=PAGES):
    """text.db with a text layer pass `layer:d` and an OCR run `ocr:q`."""
    with closing(store.connect(path)) as db:
        db.executemany(
            "INSERT INTO runs VALUES (?, ?, ?, '{}', ?, 0)",
            [
                ("layer:d", "layer", "2026-11-01T00:00:00+00:00", "2026-11-01T00:00:00+00:00"),
                ("ocr:q", "ocr", "2026-11-02T00:00:00+00:00", "2026-11-02T00:00:00+00:00"),
            ],
        )
        db.executemany(
            "INSERT INTO pages (sha256, page, run, status, text, detail) "
            "VALUES (?, ?, ?, 'ok', ?, '{}')",
            pages,
        )
        db.commit()
    return path


def privacy_db(path, serving, text, spans=lambda text: []):
    """privacy.db with one run `p` that checked every page in scope with usable text; `spans` gives
    the spans found in a page's text."""
    findings = [
        (item["sha256"], item["page"], hashlib.sha256(item["text"].encode()).hexdigest(), item)
        for item in detect.choose(serving, text)
    ]
    with closing(privacy_store.connect(path)) as db:
        db.execute(
            "INSERT INTO runs VALUES ('p', '2026-11-03T00:00:00+00:00', '{}', "
            "'2026-11-03T00:00:00+00:00', ?)",
            (len(findings),),
        )
        db.executemany(
            "INSERT INTO findings VALUES (?, ?, 'p', 'ok', ?, ?, '{}')",
            [
                (sha, page, digest, json.dumps(spans(item["text"])))
                for sha, page, digest, item in findings
            ],
        )
        db.commit()
    return path


# Text layers from real finance and meeting documents, each line repeated to page length: garbled
# ones (a font without a usable character map) and ordinary ones the rule must leave alone.
GARBLED_LAYERS = {
    # punctuation for letters and digits ("Laufende Rechnung" table of an LU commune)
    "substitution": "!\"#$%&'(($)    *'&+&,'$\"-&#)     .'/$0%$1+\"2\n"
    'AB&"ABCDD    ABDE$BE%E    ABCD!BDA!    ABC$%B"E%\n' * 4,
    # letters shifted by 29 ("Erfolgsrechnung Rechnung Einwohnergemeinde")
    "shifted": "(UIROJVUHFKQXQJ 5HFKQXQJ(LQZRKQHUJHPHLQGH *HPHLQGH)ULFN "
    "(UIROJVUHFKQXQJ$UWHQJOLHGHUXQJ 5HFKQXQJ %XGJHW 5HFKQXQJ $XIZDQ\n" * 3,
    # other letters for letters ("Gemeindeversammlung vom Donnerstag, 28. November 2024")
    "other letters": "ĞŵĞŝŶĚĞǀĞƌƐĂŵŵůƵŶŐǀŽŵŽŶŶĞƌƐƚĂŐ͕ Ϯϴ͘ EŽǀĞŵďĞƌϮϬϮϰ͕ ϮϬ͘ ϬϬhŚƌ\n" * 5,  # noqa: RUF001
}
CLEAN_LAYERS = {
    "german": "Die Erfolgsrechnung 2017 der Einwohnergemeinde schliesst mit einem "
    "Aufwandsüberschuss von CHF 1‘056‘917.92 ab. Budgetiert war ein Ertragsüberschuss.\n" * 3,  # noqa: RUF001
    "french": "Procès-verbal de la séance du Conseil communal du 22 avril 2026. Le budget "
    "présente un excédent de charges; la commission des finances recommande de l'accepter.\n" * 3,
    "figures": "9100   Allgemeine Gemeindesteuern        287’047     22’260’432       90’000\n"  # noqa: RUF001
    "9610   Zinsen                            185’572         25’424      174’800\n" * 4,  # noqa: RUF001
    "rules": "Stadtrat ________________________________________________ Protokoll Nr. 54\n"
    "************** ****** Sitzung vom Donnerstag, 5. November 1998, 20.35 Uhr\n" * 3,
}
