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

## Usage

```bash
# 1. Build the container image (PyMuPDF 1.28.2 + pdf-png + check-rows)
docker build -t tractanda-fin:8-clean extract/finance/image

# 2. Generate isolated tasks with pre-rendered text outside git
uv run python extract/finance/build_tasks.py pilot3 deep 1056 1024 4006 4182 2043 501

# 3. Run via Harbor
RUNS_DIR="$(dirname "$RAW_DATA_DIR")/runs/harbor-finance"
HARBOR_REPO=/path/to/harbor-env CLAUDE_OAUTH_ENV=/path/to/.env \
  extract/finance/run.sh pilot3 \
  "$RUNS_DIR/tasks/pilot3" \
  "$RUNS_DIR/jobs" 6 claude-haiku-5-5 \
  --ae CLAUDE_CODE_AUTO_COMPACT_WINDOW=90000

# 4. Report usage & score against official cantonal datasets (LU, AG, BE)
uv run python extract/finance/report.py "$RUNS_DIR/jobs/pilot3"
uv run --with openpyxl python extract/finance/score_official.py \
  "$RUNS_DIR/jobs/pilot3"
```
