"""The Harbor finance extraction (extract/finance): the task builder and check-rows."""

import importlib.util
import json
from pathlib import Path

import pytest


def load_check_rows():
    script = Path(__file__).parents[1] / "extract/finance/image/check_rows.py"
    cr_spec = importlib.util.spec_from_file_location("check_rows", script)
    mod = importlib.util.module_from_spec(cr_spec)
    cr_spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("bad", ["1,234", "1'234 (2023)", "1 234 2023"])
def test_harbor_parse_number_rejects_ambiguous_and_stray(bad):
    cr = load_check_rows()
    assert cr.parse_number(bad) is None


def test_harbor_parse_number_percent_only_when_allowed():
    cr = load_check_rows()
    assert cr.parse_number("112%") is None
    assert str(cr.parse_number("112%", allow_percent=True)) == "112"


def test_harbor_identity_mismatch_warns_without_forcing_sign_flip(tmp_path, monkeypatch):
    import pymupdf

    cr = load_check_rows()
    ws = tmp_path / "ws"
    raw = tmp_path / "raw"
    (ws / ".meta").mkdir(parents=True)
    (ws / "text").mkdir(parents=True)
    raw.mkdir()

    sha = "a" * 64
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        page.insert_text((72, 72), "Erfolgsrechnung 2024", fontsize=14)
        page.insert_text((72, 100), "Total Aufwand 1'000.00", fontsize=11)
        page.insert_text((72, 120), "Total Ertrag 1'200.00", fontsize=11)
        page.insert_text((72, 140), "Gesamtergebnis -200.00", fontsize=11)
        pdf.save(raw / f"{sha}.pdf")

    (ws / ".meta/docs.json").write_text(
        json.dumps(
            [{"id": "d01", "sha256": sha, "years": "2024", "sections": {"accounts": [[1, 1]]}}]
        )
    )
    (ws / ".meta/keys.json").write_text(json.dumps(["expense", "revenue", "result"]))
    (ws / "rows.jsonl").write_text(
        json.dumps(
            {
                "year": 2024,
                "kind": "accounts",
                "doc": "d01",
                "std": "HRM2",
                "unit": 1,
                "sign": "as_printed",
                "sign_evidence": "Gesamtergebnis",
                "fig": {
                    "expense": [1000, 1, "1'000.00", "Total Aufwand"],
                    "revenue": [1200, 1, "1'200.00", "Total Ertrag"],
                    "result": [-200, 1, "-200.00", "Gesamtergebnis"],
                },
            }
        )
        + "\n"
    )
    out = tmp_path / "verifier"
    monkeypatch.setattr(cr, "HOME", ws)
    monkeypatch.setattr(cr, "RAW", raw)
    monkeypatch.setattr(cr, "ROWS", ws / "rows.jsonl")

    rc = cr.check(str(out))
    assert rc == 0
    details = json.loads((out / "details.json").read_text())
    assert not details["problems"]
    assert any("opposite sign" in w and "write -" not in w for w in details["warnings"])


def load_build_tasks():
    script = Path(__file__).parents[1] / "extract/finance/build_tasks.py"
    bt_spec = importlib.util.spec_from_file_location("build_tasks", script)
    mod = importlib.util.module_from_spec(bt_spec)
    bt_spec.loader.exec_module(mod)
    return mod


def test_format_ocr_text_strips_html_table_markup():
    bt = load_build_tasks()
    raw = (
        "Bilanz 2023\n"
        "<table border=1 style='margin: auto;'>"
        "<tr><td style='text-align: center;'>204</td><td>Passive Rechnungsabgrenzung</td>"
        "<td></td><td>247.10</td></tr>"
        "</table>"
    )
    out = bt.format_ocr_text(raw)
    assert "<table" not in out and "<td" not in out
    assert "Bilanz 2023" in out
    assert "204  |  Passive Rechnungsabgrenzung  |    |  247.10" in out


def test_render_pdf_text_uses_ocr_fallback_for_sparse_pages(tmp_path):
    import pymupdf

    bt = load_build_tasks()
    pdf_path = tmp_path / "scan.pdf"
    with pymupdf.open() as doc:
        doc.new_page(width=595, height=842)
        doc.save(pdf_path)

    out_txt = tmp_path / "d01.txt"
    tn, on, sn = bt.render_pdf_text(
        pdf_path, "d01", out_txt, ocr_pages={1: "Ergebnis  |  12'345.00"}
    )
    assert (tn, on, sn) == (0, 1, 0)
    content = out_txt.read_text()
    assert "=== PAGE 1 === [ocr:" in content
    assert "Ergebnis  |  12'345.00" in content


def test_harbor_hrm_std_mismatch_warns_and_preserves_notes(tmp_path, monkeypatch):
    import pymupdf

    cr = load_check_rows()
    ws = tmp_path / "ws"
    raw = tmp_path / "raw"
    (ws / ".meta").mkdir(parents=True)
    (ws / "text").mkdir(parents=True)
    raw.mkdir()

    sha = "b" * 64
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        page.insert_text((72, 72), "32 Passivzinsen 5'000.00", fontsize=11)
        page.insert_text((72, 92), "Ergebnis aus betrieblicher Tätigkeit 1'200.00", fontsize=11)
        pdf.save(raw / f"{sha}.pdf")

    (ws / ".meta/docs.json").write_text(
        json.dumps(
            [
                {
                    "id": "d01",
                    "sha256": sha,
                    "years": "2018",
                    "sections": {"accounts": [[1, 1]], "budget": [[1, 1]]},
                }
            ]
        )
    )
    (ws / ".meta/keys.json").write_text(json.dumps(["n32", "stage_activity"]))
    (ws / "rows.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "year": 2018,
                        "kind": "accounts",
                        "doc": "d01",
                        "std": "HRM2",
                        "unit": 1,
                        "fig": {"n32": [5000, 1, "5'000.00", "32 Passivzinsen"]},
                        "note": "Transition year prints account 32 alongside HRM2 labels",
                    }
                ),
                json.dumps(
                    {
                        "year": 2018,
                        "kind": "budget",
                        "doc": "d01",
                        "std": "HRM1",
                        "unit": 1,
                        "sign": "as_printed",
                        "sign_evidence": "Ergebnis aus betrieblicher Tätigkeit",
                        "fig": {
                            "stage_activity": [
                                1200,
                                1,
                                "1'200.00",
                                "Ergebnis aus betrieblicher Tätigkeit",
                            ]
                        },
                    }
                ),
            ]
        )
        + "\n"
    )
    out = tmp_path / "verifier"
    monkeypatch.setattr(cr, "HOME", ws)
    monkeypatch.setattr(cr, "RAW", raw)
    monkeypatch.setattr(cr, "ROWS", ws / "rows.jsonl")

    rc = cr.check(str(out))
    assert rc == 0
    details = json.loads((out / "details.json").read_text())
    assert not details["problems"]
    assert any("n32" in w and "HRM1" in w for w in details["warnings"])
    assert any("stage_activity" in w and "HRM2" in w for w in details["warnings"])
    assert len(details["notes"]) == 1
    assert "Transition year" in details["notes"][0]["note"]


def test_build_tasks_deep_keys_include_net_functions_balance_total_and_net_debt():
    bt = load_build_tasks()
    assert "full" not in bt.KEYS
    assert "f0_net" in bt.KEYS["deep"]
    assert "f9_net" in bt.KEYS["deep"]
    assert "balance_total" in bt.KEYS["deep"]
    assert "net_debt" in bt.KEYS["deep"]


def test_deep_mode_requires_detail_tables_or_absent(tmp_path, monkeypatch):
    lines = ["(+ Ertragsüberschuss / - Aufwandüberschuss)", "Gesamtergebnis 500.00"]
    keys = ["result", "n30", "f0_exp", "balance_total", "stage_activity"]
    row = {
        "year": 2024,
        "kind": "accounts",
        "doc": "d01",
        "std": "HRM2",
        "unit": 1,
        "sign": "as_printed",
        "sign_evidence": "(+ Ertragsüberschuss / - Aufwandüberschuss)",
        "fig": {"result": [500, 1, "500.00", "Gesamtergebnis"]},
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, keys, [row], years="2024")
    assert rc == 1
    for table in ("nature", "function", "balance", "stages"):
        assert any(f"no {table} figures" in p for p in details["problems"])


def test_deep_mode_accepts_tables_declared_absent(tmp_path, monkeypatch):
    lines = ["(+ Ertragsüberschuss / - Aufwandüberschuss)", "Gesamtergebnis 500.00"]
    keys = ["result", "n30", "f0_exp", "balance_total", "stage_activity"]
    row = {
        "year": 2024,
        "kind": "accounts",
        "doc": "d01",
        "std": "HRM2",
        "unit": 1,
        "sign": "as_printed",
        "sign_evidence": "(+ Ertragsüberschuss / - Aufwandüberschuss)",
        "fig": {"result": [500, 1, "500.00", "Gesamtergebnis"]},
        "absent": {"nature": [1], "function": [1], "balance": [1], "stages": [1]},
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, keys, [row], years="2024")
    assert rc == 0, details["problems"]
    bad = dict(row, absent={"nature": [9]})
    rc, details = run_check_rows(tmp_path / "b", monkeypatch, lines, keys, [bad], years="2024")
    assert any("absent nature needs the pages inspected" in p for p in details["problems"])


def run_check_rows(tmp_path, monkeypatch, lines, keys, rows, years="2020"):
    """check-rows on one generated page holding `lines`, with `rows` as rows.jsonl."""
    import pymupdf

    cr = load_check_rows()
    ws = tmp_path / "ws"
    raw = tmp_path / "raw"
    (ws / ".meta").mkdir(parents=True)
    (ws / "text").mkdir(parents=True)
    raw.mkdir()
    sha = "c" * 64
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        for i, line in enumerate(lines):
            page.insert_text((72, 72 + 20 * i), line, fontsize=11)
        pdf.save(raw / f"{sha}.pdf")
    (ws / ".meta/docs.json").write_text(
        json.dumps(
            [{"id": "d01", "sha256": sha, "years": years, "sections": {"accounts": [[1, 1]]}}]
        )
    )
    (ws / ".meta/keys.json").write_text(json.dumps(keys))
    (ws / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    out = tmp_path / "verifier"
    monkeypatch.setattr(cr, "HOME", ws)
    monkeypatch.setattr(cr, "RAW", raw)
    monkeypatch.setattr(cr, "ROWS", ws / "rows.jsonl")
    rc = cr.check(str(out))
    return rc, json.loads((out / "details.json").read_text())


STAGES = ["stage_activity", "stage_finance", "stage_ordinary", "stage_extraordinary", "result"]


def staged_row(fig, sign="as_printed", evidence=None):
    """A row of 2020 accounts; the sign evidence defaults to the first figure's label."""
    evidence = evidence or next(iter(fig.values()))[3]
    return {
        "year": 2020,
        "kind": "accounts",
        "doc": "d01",
        "std": "HRM2",
        "unit": 1,
        "sign": sign,
        "sign_evidence": evidence,
        "fig": fig,
    }


def test_stage_keys_are_named_by_content():
    bt = load_build_tasks()
    assert bt.STAGED == ["stage_activity", "stage_finance", "stage_ordinary", "stage_extraordinary"]
    assert not any("operating" in k or "ordinary_result" in k for k in bt.KEYS["deep"])


def test_stages_in_order_pass(tmp_path, monkeypatch):
    lines = [
        "Ergebnis aus betrieblicher Tätigkeit 254'999",
        "Finanzergebnis 52'569",
        "Operatives Ergebnis 307'568",
        "Ausserordentliches Ergebnis 0",
        "Gesamtergebnis Erfolgsrechnung 307'568",
    ]
    fig = {
        "stage_activity": [254999, 1, "254'999", "Ergebnis aus betrieblicher Tätigkeit"],
        "stage_finance": [52569, 1, "52'569", "Finanzergebnis"],
        "stage_ordinary": [307568, 1, "307'568", "Operatives Ergebnis"],
        "stage_extraordinary": [0, 1, "0", "Ausserordentliches Ergebnis"],
        "result": [307568, 1, "307'568", "Gesamtergebnis Erfolgsrechnung"],
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, STAGES, [staged_row(fig)])
    assert rc == 0
    assert not details["problems"]


def test_stage_label_of_another_stage_is_a_problem(tmp_path, monkeypatch):
    # The pattern of the LU run of 2026-12-03: "Operatives Ergebnis" under the stage 1 key.
    lines = ["Operatives Ergebnis 307'568", "Ergebnis aus betrieblicher Tätigkeit 254'999"]
    fig = {
        "stage_activity": [307568, 1, "307'568", "Operatives Ergebnis"],
        "stage_ordinary": [254999, 1, "254'999", "Ergebnis aus betrieblicher Tätigkeit"],
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, STAGES, [staged_row(fig)])
    assert rc == 1
    assert any("use stage_ordinary" in p for p in details["problems"])
    assert any("use stage_activity" in p for p in details["problems"])


def test_italian_risultato_operativo_is_stage_one(tmp_path, monkeypatch):
    lines = ["RISULTATO OPERATIVO -5'608'750.00", "RISULTATO ORDINARIO -5'487'292.00"]
    fig = {
        "stage_activity": [-5608750, 1, "-5'608'750.00", "RISULTATO OPERATIVO"],
        "stage_ordinary": [-5487292, 1, "-5'487'292.00", "RISULTATO ORDINARIO"],
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, STAGES, [staged_row(fig)])
    assert rc == 0
    assert not details["problems"]


def test_swapped_stage_figures_are_a_problem(tmp_path, monkeypatch):
    # Labels that name no stage: only the arithmetic shows the swap.
    lines = ["Zwischenergebnis A 307'568", "Finanzen 52'569", "Zwischenergebnis B 254'999"]
    fig = {
        "stage_activity": [307568, 1, "307'568", "Zwischenergebnis A"],
        "stage_finance": [52569, 1, "52'569", "Finanzen"],
        "stage_ordinary": [254999, 1, "254'999", "Zwischenergebnis B"],
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, STAGES, [staged_row(fig)])
    assert rc == 1
    assert any("are swapped" in p for p in details["problems"])


def test_stage_sum_broken_in_source_only_warns(tmp_path, monkeypatch):
    lines = ["Zwischenergebnis A 100", "Finanzen 10", "Zwischenergebnis B 500"]
    fig = {
        "stage_activity": [100, 1, "100", "Zwischenergebnis A"],
        "stage_finance": [10, 1, "10", "Finanzen"],
        "stage_ordinary": [500, 1, "500", "Zwischenergebnis B"],
    }
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, STAGES, [staged_row(fig)])
    assert rc == 0
    assert not details["problems"]
    assert any("does not hold" in w for w in details["warnings"])


@pytest.mark.parametrize("label", ["sf", "", "fin", "3 0"])
def test_abbreviated_label_is_a_problem(tmp_path, monkeypatch, label):
    lines = ["Selbstfinanzierung 1'105'930"]
    fig = {"self_financing": [1105930, 1, "1'105'930", label]}
    rc, details = run_check_rows(
        tmp_path, monkeypatch, lines, ["self_financing"], [staged_row(fig)]
    )
    assert rc == 1
    assert any("must be the row label as printed" in p for p in details["problems"])


def test_self_financing_from_cash_flow_statement_is_a_problem(tmp_path, monkeypatch):
    lines = ["Geldfluss aus betrieblicher Tätigkeit 1'240'000", "Selbstfinanzierung 1'105'930"]
    wrong = {"self_financing": [1240000, 1, "1'240'000", "Geldfluss aus betrieblicher Tätigkeit"]}
    rc, details = run_check_rows(
        tmp_path, monkeypatch, lines, ["self_financing"], [staged_row(wrong)]
    )
    assert rc == 1
    assert any("cash-flow statement" in p for p in details["problems"])


def result_row(value, printed, sign, evidence, label="Jahresergebnis"):
    return staged_row({"result": [value, 1, printed, label]}, sign=sign, evidence=evidence)


def test_result_sign_must_be_declared(tmp_path, monkeypatch):
    lines = ["Jahresergebnis 226'157.40"]
    row = result_row(226157.4, "226'157.40", "as_printed", "Jahresergebnis")
    del row["sign"]
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 1
    assert any("sign must be one of" in p for p in details["problems"])


def test_inverted_convention_with_evidence_passes(tmp_path, monkeypatch):
    lines = ["Jahresergebnis (-Gewinn, +Verlust)", "Jahresergebnis -226'157.40"]
    row = result_row(226157.4, "-226'157.40", "inverted", "(-Gewinn, +Verlust)")
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 0, details["problems"]


def test_as_printed_against_inverted_evidence_is_a_problem(tmp_path, monkeypatch):
    # The pattern of Emmen in the LU run of 2026-12-03: an inverted table read as printed.
    lines = ["Jahresergebnis (-Gewinn, +Verlust)", "Jahresergebnis -226'157.40"]
    row = result_row(-226157.4, "-226'157.40", "as_printed", "(-Gewinn, +Verlust)")
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 1
    assert any("prints a surplus with a minus" in p for p in details["problems"])


@pytest.mark.parametrize(
    ("value", "printed", "sign", "message"),
    [
        (226157.4, "-226'157.40", "as_printed", "differ in sign"),
        (-226157.4, "-226'157.40", "inverted", "keeps the sign"),
        (-226157.4, "-226'157.40", "by_label", "without a sign"),
    ],
)
def test_result_must_follow_its_declared_sign(tmp_path, monkeypatch, value, printed, sign, message):
    lines = ["Aufwand- / Ertragsüberschuss", f"Jahresergebnis {printed}"]
    row = result_row(value, printed, sign, "Aufwand- / Ertragsüberschuss")
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 1
    assert any(message in p for p in details["problems"])


def test_deficit_by_label_passes(tmp_path, monkeypatch):
    lines = ["Aufwandüberschuss 549'396"]
    row = result_row(-549396, "549'396", "by_label", "Aufwandüberschuss", label="Aufwandüberschuss")
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 0, details["problems"]


def test_sign_evidence_must_be_printed_near_the_result(tmp_path, monkeypatch):
    lines = [
        "Erfolgsrechnung der Einwohnergemeinde, Zusammenzug nach Sachgruppen",
        "Jahresergebnis 226'157.40",
    ]
    row = result_row(226157.4, "226'157.40", "as_printed", "(+ Gewinn / - Verlust)")
    rc, details = run_check_rows(tmp_path, monkeypatch, lines, ["result"], [row])
    assert rc == 1
    assert any("not found on d01" in p for p in details["problems"])


def test_sign_evidence_on_a_scan_is_not_searched(tmp_path, monkeypatch):
    row = result_row(226157.4, "226'157.40", "as_printed", "(+ Gewinn / - Verlust)")
    _, details = run_check_rows(tmp_path, monkeypatch, [], ["result"], [row])
    assert not any("sign_evidence" in p for p in details["problems"])


def budget_row(year, value, own=True, also=None):
    row = {
        "year": year,
        "kind": "budget",
        "doc": "d01",
        "std": "HRM2",
        "unit": 1,
        "sign": "as_printed",
        "sign_evidence": "Gesamtergebnis",
        "fig": {"result": [value, 1, f"{value:,}".replace(",", "'"), "Gesamtergebnis"]},
    }
    if not own:
        row["own"] = False
    if also:
        row["also"] = also
    return row


PLAN_PAGE = [
    "Aufgaben- und Finanzplan 2021 - 2024: Budget 2021, Planjahre 2022 bis 2024 (P)",
    "Gesamtergebnis -993'128 982'351 41'483 -120'000",
]


def test_plan_columns_are_not_budgets(tmp_path, monkeypatch):
    # The pattern of Emmen with Sonnet on 2026-12-03: AFP plan years taken as later budgets.
    rows = [budget_row(2021, -120000), budget_row(2022, -993128, own=False)]
    rc, details = run_check_rows(
        tmp_path, monkeypatch, PLAN_PAGE, ["result"], rows, years="2021,2022,2023,2024"
    )
    assert rc == 1
    assert any("2022 budget: comparison figures from d01" in p for p in details["problems"])


def test_plan_years_in_also_are_not_budgets(tmp_path, monkeypatch):
    rows = [budget_row(2021, -120000, also=[[2023, "budget", 982351, "982'351"]])]
    rc, details = run_check_rows(
        tmp_path, monkeypatch, PLAN_PAGE, ["result"], rows, years="2021,2022,2023,2024"
    )
    assert rc == 1
    assert any("2023 budget: comparison figures" in p for p in details["problems"])


def test_plan_year_without_own_row_uses_the_first_year(tmp_path, monkeypatch):
    rows = [budget_row(2022, -993128, own=False)]
    _, details = run_check_rows(
        tmp_path, monkeypatch, PLAN_PAGE, ["result"], rows, years="2021,2022,2023,2024"
    )
    assert any("a document of 2021" in p for p in details["problems"])


def test_earlier_comparison_columns_pass(tmp_path, monkeypatch):
    page = [
        "Budget 2022 mit Vergleich Budget 2021 und Rechnung 2020 der Einwohnergemeinde",
        "Gesamtergebnis -120'000 41'483",
    ]
    rows = [budget_row(2022, -120000), budget_row(2021, 41483, own=False)]
    _, details = run_check_rows(tmp_path, monkeypatch, page, ["result"], rows, years="2022")
    assert not any("comparison figures" in p for p in details["problems"]), details["problems"]
