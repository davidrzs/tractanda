# Harbor commune-scoped financial extraction (v4)

Minimal, regex-free, commune-isolated agentic extraction for Swiss municipal budgets and accounts.
Tasks and job outputs live outside git (default: `$(dirname "$RAW_DATA_DIR")/runs/harbor-finance/`).

## Design

- **Zero search heuristics or truncation caps:** `build_tasks.py` pre-renders every page of each
  task's PDFs once (using pinned `PyMuPDF 1.28.2`) into `/workspace/text/<id>.txt` with upright
  column-preserving layout, embedded PDF bookmarks at the top, and `=== PAGE N ===` markers,
  alongside `/workspace/docs.tsv`. Inside the container, the agent navigates directly with standard
  tools (`Grep`, `Read`, `python3`).
- **Hard per-commune isolation:** `build_tasks.py` creates a per-task hardlink directory containing
  *only* that task's PDFs (0 extra disk space on the same filesystem) and bind-mounts it read-only
  at `/data/raw`. Containers have `network_mode = "allowlist"` (`api.anthropic.com` only) and
  `run.sh` explicitly disables `WebSearch` and `WebFetch`.
- **Adaptive windowing:** communes with `>30` documents or `>8` distinct financial years are split
  into overlapping 5-year windows (`--overlap=1`) with undated docs attached to the latest window.
- **Two minimal container helpers (`image/`):**
  - `pdf-png` (~75 lines): renders up to 6 PDF pages upright to PNG (default 150 DPI) for scans or
    dense tables.
  - `check-rows`: deterministic validator checking JSONL schema, strict `Decimal` number parsing,
    verbatim page grounding, balanced-total rejection, year coverage, and non-blocking review
    warnings for sign conventions and accounting identities (`revenue - expense = result`,
    `invest_out - invest_in = invest_net`, `self_financing - invest_net = financing_result`).
    Rejected outright: row labels that are not printed words (fewer than 4 letters), labels
    that name another stage than their key, self-financing taken from the cash-flow statement,
    and `stage_activity` / `stage_ordinary` swapped (the stages add up only the other way round).
- **The sign convention is declared per table** (`sign`: `as_printed`, `inverted` or `by_label`,
  with `sign_evidence` quoted from the result's page or the two before it). `check-rows` checks
  every result against it and rejects `as_printed` when the quoted words print a surplus with a
  minus (`(-Gewinn, +Verlust)`). In the LU run of 2026-12-03, 4 % of the results had the wrong
  sign, most where the table was inverted and the printed sign was kept.
- **Detail tables are required in deep mode:** each year/kind read from its own document needs
  figures by nature and by function, the balance sheet (accounts) and the stages (HRM2), or an
  `absent` entry naming the pages inspected.
- **Each figure once:** a split commune's windows hold the documents of the neighbouring years
  as context, but each extracts only its own years (`.meta/years.json`), so one task reads each
  year. Within a task, `check-rows` rejects the same figure from two documents (rounded or not)
  unless the rows mark different versions (`version`: proposed, adopted, supplementary). In the
  LU run with Sonnet, 2.6 % of the figures had been read twice with different values, nearly all
  the same figure in a rounded printing.
- **Plan columns are not budgets:** `own:false` figures (and `also`) must be for a year up to the
  document's own year; later years come from the plan columns of a financial plan (AFP `P`) and
  are rejected.
- **Model:** Claude Sonnet 5.5. On seven tasks where Claude Haiku 5.5 had failed (2026-12-03),
  Sonnet finished all without open problems, took the whole-commune result where Haiku took the
  general budget's, and returned twice the figures in half the time, at about 6.4 times the cost.
- **Stage keys are named by content** (`stage_activity`, `stage_finance`, `stage_ordinary`,
  `stage_extraordinary`): "operating" and "operativ" are false friends across the languages;
  German "Operatives Ergebnis" is stages 1 + 2, Italian "Risultato operativo" stage 1. Runs
  before image `tractanda-fin:9` used `operating_result`, `financial_result`, `ordinary_result`
  and `extraordinary_result`, often with the first and third swapped.

## Usage

```bash
# 1. Build the container image (PyMuPDF 1.28.2 + pdf-png + check-rows)
docker build -t tractanda-fin:12 extract/finance/image

# 2. Generate isolated tasks with pre-rendered text outside git
uv run python extract/finance/build_tasks.py pilot3 deep 1056 1024 4006 4182 2043 501

# 3. Run via Harbor
RUNS_DIR="$(dirname "$RAW_DATA_DIR")/runs/harbor-finance"
HARBOR_REPO=/path/to/harbor-env CLAUDE_OAUTH_ENV=/path/to/.env \
  extract/finance/run.sh pilot3 \
  "$RUNS_DIR/tasks/pilot3" \
  "$RUNS_DIR/jobs" 20 claude-sonnet-5-5 \
  --ae CLAUDE_CODE_AUTO_COMPACT_WINDOW=90000

# 4. Import into process.db; `opencommune build` then takes the figures of the passed tasks
uv run opencommune finance import "$RUNS_DIR/jobs/pilot3"

# 5. Report usage & score against official cantonal datasets (LU, AG, BE)
uv run python extract/finance/report.py "$RUNS_DIR/jobs/pilot3"
uv run --with openpyxl python extract/finance/score_official.py \
  "$RUNS_DIR/jobs/pilot3"
```
