# Crawler services

systemd user units that run `deploy/crawl.sh` from this checkout. The crawler only discovers and
downloads documents; processing is a separate stage. The backlog and the daily refresh work on the
same collectors' checkpoints and take turns through `$DATA_DIR/archive-jobs.lock`; the weekly pass
over the curated sources takes `$DATA_DIR/curated-jobs.lock` and runs beside them. A job that waits
more than four hours gives up and the next timer tries again. Run manual download commands only
while the timers are stopped, or under the matching lock with `flock`.

1. `tractanda-crawl-backlog`: works through the discovered i-web, linked-archive and WordPress inventories
   in finite batches per commune, five minutes after boot and two minutes after the previous pass
   ends. The batches keep the work fair between communes; checkpoints keep the rest for the next
   pass.
2. `tractanda-crawl-refresh`: daily at 03:00 (Europe/Zurich), rechecks the oldest access observations
   (`tractanda access-recheck`) and looks for new publications, least recently refreshed communes
   first. It rotates through the archive; it does not check every commune every day.
3. `tractanda-crawl-fetch`: Sundays at 05:00 (Europe/Zurich), one pass over the curated sources in
   `data/communes.yaml`.

Before each pass, `deploy/crawl.sh` builds the TLS issuer bundle (`deploy/tls-intermediates/`).
Before each stage it runs `tractanda storage-check` and ends the pass, keeping all checkpoints,
when the raw disk is below its reserve (`RAW_MIN_FREE_BYTES`). A failed stage is logged and the next
one runs.

The linked-archive and WordPress stages run with five workers (`TRACTANDA_DOWNLOAD_WORKERS`, 1 to
8); the i-web stage runs with one, two seconds apart, because one hosting network serves all of its
communes, about 500. In the backlog, i-web and the linked archives run side by side for up to 45
minutes, and a linked archive's turn may last that long. Workers and processes share the per-host
and per-network rate limits, through the times of the last requests in `$DATA_DIR/politeness`, and
the robots.txt rules. A drained inventory means every discovered URL was handled, not that a
commune's whole website is archived.

The units expect the checkout at `~/tractanda`; change `WorkingDirectory` otherwise. The script
runs `.venv/bin/tractanda`, so run `uv sync` (or `make setup`) in the checkout first.

```sh
mkdir -p ~/.config/systemd/user
cp deploy/crawler/tractanda-crawl-*.service deploy/crawler/tractanda-crawl-*.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now tractanda-crawl-backlog.timer tractanda-crawl-refresh.timer tractanda-crawl-fetch.timer
loginctl enable-linger "$USER"   # keep the timers running without an open session
```

Logs: `journalctl --user -u 'tractanda-crawl-*'`. Stop everything with
`systemctl --user disable --now tractanda-crawl-backlog.timer tractanda-crawl-refresh.timer tractanda-crawl-fetch.timer`.
