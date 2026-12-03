Extract the financial figures of the budgets and accounts of the commune {commune} into `/workspace/rows.jsonl`. Every figure is copied verbatim from a page you inspected and names that page. Work economically. A missing figure is fine; a guessed or computed one is an error.{years}

## Files and tools in `/workspace`

- `/workspace/docs.tsv`: index of this commune's documents (`id`, `years`, `kind`, `pages`, `text_pages`, `ocr_pages`, `scan_pages`, `title`). Note: `kind` page ranges come from an automated classifier and can be wrong or partial.
- `/workspace/text/<id>.txt`: complete upright text of every page of each PDF (`=== PAGE N ===` markers, PDF bookmarks at the top when present, OCR text marked `[ocr]` for pre-OCR'd scans, zero truncation). Search across all documents with `Grep` / `rg`, read pages with `Read`, or inspect tables with `python3` if needed.
- `pdf-png ID PAGES [--dpi 150]`: render up to 6 pages of a PDF to PNG (for raw scanned pages marked `[sparse]`/`[garbled]` or any dense/ambiguous table, including digital text or `[ocr]` pages), then inspect the PNG with `Read`.
- `check-rows`: validates `/workspace/rows.jsonl` (schema, verbatim page grounding, signs, accounting identities, year coverage). Run it before finishing.

## Output format (`/workspace/rows.jsonl`)

Write one JSON object per line, one for each `(year, kind, doc, scope)` you extract figures from:

```json
{"year":2024,"kind":"budget","doc":"d31","std":"HRM2","unit":1,"sign":"as_printed","sign_evidence":"(+ avanzo / - disavanzo)","fig":{"result":[-3647500,21,"-3'647'500.00","Presunto risultato totale d'esercizio"],"invest_net":[21990268,21,"21'990'268.00","Onere netto per investimenti"]},"also":[[2023,"budget",-4003500,"-4'003'500.00"]],"absent":{"nature":[3,4,21,22],"function":[3,4,21,22]}}
```

- `fig`: key -> `[value in CHF, page, number exactly as printed, row label as printed]`. The label is the row's own words as printed on that page (e.g. `Gesamtergebnis Erfolgsrechnung`, `30 Personalaufwand`), never an abbreviation, a key name or empty; `check-rows` rejects labels with fewer than 4 letters.
- `unit`: `1`, `1000`, or `1000000` (`value = printed * unit`, except `tax_rate` which is unscaled)
- `std`: `"HRM2"` (also MCH2, MCA2, RMSG: identified by accounts `34` Finanzaufwand / Charges financières / Spese finanziarie, `35`/`45` Fonds & Spezialfinanzierungen, `36`/`46` Transferaufwand/-ertrag, `38`/`48` Ausserordentlicher, `40` Fiskalertrag, `42` Entgelte, `44` Finanzertrag, absence of `32`, balance sheet `14` Verwaltungsvermögen / `29` Eigenkapital; usually staged, though GE MCH2 uses a flat `Compte de fonctionnement` and some TG/TI tables are flat or subtitled `Gestione corrente`), `"HRM1"` (also MCH1, MCA1, incl. VD communes through 2025: `32` Passivzinsen / Intérêts passifs / Interessi passivi, `35`/`45` Entschädigungen/Rückerstattungen, `38`/`48` Einlagen/Entnahmen Spezialfinanzierungen, `40` Steuern / Impôts, `42` Vermögenserträge, `43` Entgelte, flat statement), or `"?"` when no chart-of-accounts cues appear.
- `sign`: required when `fig` holds a result (`result`, `result_general`, `stage_*`): how the table prints the sign of its results. `"as_printed"`: a printed minus means a deficit. `"inverted"`: a printed minus (or brackets) means a surplus, as in tables that print expenses minus revenue, `(-Gewinn, +Verlust)`, `(+ Aufwandüberschuss / - Ertragsüberschuss)` or credit-negative exports. `"by_label"`: the numbers are printed without a sign and the row label says surplus or deficit (`Ertragsüberschuss` / `Aufwandüberschuss`, `Excédent de revenus` / `de charges`). Decide it for each table from what it prints; do not assume a convention from the canton.
- `sign_evidence`: the printed words that show this convention, copied from the result's page or the two pages before it (a column or table header such as `(-Gewinn, +Verlust)`, a label such as `Aufwandüberschuss`, or a sentence of the commentary). `check-rows` looks for them there and checks every result against `sign`.
- `absent`: in deep mode, for a year/kind extracted from its own document: the detail tables it does not print, each with the pages you inspected for it: `{"nature": [pages], "function": [pages], "balance": [pages], "stages": [pages]}`. Every year/kind needs either figures or an `absent` entry for `nature` and `function`, for `balance` when it is accounts, and for `stages` when `std` is `HRM2`; `check-rows` rejects the year/kind otherwise.
- `scope`: omit for whole commune (`Gesamthaushalt`, incl. special financings). Use `"scope":"general"` for tax-funded general budget only (`Allgemeiner Haushalt`, `ohne Spezialfinanzierungen`). Use `"scope":"unknown"` if genuinely unclear.
- `also`: optional comparison-column results from the same table as `result`: `[[year, kind, value, printed], ...]`.
- `own`: `"own":false` when figures come from a comparison column of a later document because the year's own document is missing, unreadable, or lacks whole-commune figures. A comparison column holds an earlier year (or, in accounts, the budget of the same year); `check-rows` rejects `own:false` figures for a year after the document's own year.
- `version`: only when one year/kind has two genuinely different versions of the same figures in different documents: `"proposed"` (Antrag, Entwurf, projet, proposta), `"adopted"` (beschlossen, as approved, possibly amended) or `"supplementary"` (Nachtragsbudget, Nachtragskredit). Both lines then carry their `version`.
- `note`: short comment whenever anything looks fishy, ambiguous, or noteworthy (e.g. accounting identity does not hold in the source, suspected typo/sign convention in the PDF, mixed scope, draft vs adopted, supplementary budget, unusual HRM1/HRM2 mix, or OCR/scan uncertainty). Never alter a genuine printed figure just to silence a warning — keep the source figure and explain it in `note`.

If a year/kind has documents with NO usable key figure at all, write a gap line instead:

```json
{"year":2015,"kind":"accounts","gap":"unreadable","note":"scan, inspected p1-6, summary not legible"}
```

Reasons: `no_summary`, `unreadable`, `other_entity`, `not_financial`. Never write a gap if at least one key figure is printed (e.g. `result` in the cash-flow statement / Geldflussrechnung, balance sheet, or assembly motion). Never write placeholder gaps ("pending" / "not yet extracted").

## Keys

{keys}

## Rules

1. **Political commune only** (Einwohnergemeinde, Politische Gemeinde, Gemeinde, commune, comune, vischnaunca). Skip school/church communes, Bürgergemeinde, bourgeoisie, patriziato, utilities, associations, foundations.
2. **Copy, never compute.** Only include printed numbers from tables (or exact figures from motions when no summary table exists); never sum, subtract, or estimate.
3. **Headline figures first, then detail:** for each year/kind, locate and verify the headline figures (`result`, `expense`, `revenue`, `invest_*`, `tax_rate`) before filling nature/function/balance tables so every covered year has its headline result.
4. **Own column first:** use comparison columns (`"own":false`) to fill years whose own document is missing, unreadable, or prints only the general budget while a later document prints whole-commune figures. **Never extract plan columns:** the later years of a financial plan (Finanzplan, Aufgaben- und Finanzplan / AFP columns marked `P` or `Plan`, plan financier, piano finanziario) are forecasts, not budgets; take a year's budget only from that year's own budget or from a comparison column of a later document.
5. **Signs — READ CAREFULLY:**
   - Gross amounts (`expense`, `revenue`, `invest_out`, `invest_in`) and nature/balance magnitudes are positive (unless a group itself has a genuine negative net balance; watch credit-negative accounting exports that print all `40`–`49` revenues or `20`/`29` Passiven with a leading minus).
   - Results (`result`, `result_general`, `stage_activity`, `stage_finance`, `stage_ordinary`, `stage_extraordinary`, `financing_result`) are **positive (+) for a surplus** (`Ertragsüberschuss`, `Gewinn`, `Excédent de revenus`, `Avanzo`) and **negative (-) for a deficit** (`Aufwandüberschuss`, `Verlust`, `Excédent de charges`, `Disavanzo`).
   - **Check each table's sign convention and record it in `sign` with its `sign_evidence`:** many templates print expenses minus revenue (e.g. `(- Ertragsüberschuss / + Aufwandüberschuss)` or `(-Gewinn, +Verlust)` or brackets `(740'609)` on a surplus; in Canton Lucerne about half of all tables), while others print standard signs (negative = deficit). Documents of the same commune can differ, and so can its budget and accounts. Read the column and table headers and the row label, confirm with `revenue - expense` and the commentary, and keep `printed` verbatim.
   - `invest_net` is spending minus receipts (net investment spending is positive).
   - Never extract balanced totals (`expense == revenue` including closing entry) or a `0` result from a balanced `Leistungsgruppen` table.
6. **Each figure once:** a figure printed in several documents (the budget itself, the invitation to the assembly, a comparison column of the next year) is recorded once: from the year's own document, in its most precise printing (francs and cents rather than thousands). Keep two lines for one year/kind only when they are genuinely different versions (proposed and adopted, or a supplementary budget), each marked with `version`. `check-rows` rejects the same figure from two documents, rounded or not, unless their `version` differs.
7. **Scans:** inspect up to 6 pages per scanned document with `pdf-png` (contents & summary pages first) and view with `Read`. Name the inspected pages in `note` if writing a gap.
8. **Detail tables for every year (deep mode):** for each year/kind you extract from its own document, extract the tables by nature and by function, the balance sheet for accounts and the staged result for HRM2, or declare in `absent` that the document does not print them, naming the pages you inspected (the table of contents and the pages where such tables usually stand). A summary page alone is not enough.
9. **Complete before stopping:** Do NOT stop early or leave older years uncovered. Finish ONLY when every year/kind in `docs.tsv` has rows or a gap and `check-rows` exits 0 with zero `PROBLEM` lines (and you have reviewed every `warning` against the source, leaving a short `note` whenever a warning reflects a genuine quirk in the document). Then answer with one line.
