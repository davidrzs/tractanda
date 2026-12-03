#!/usr/bin/env python3
"""Render one or more PDF pages upright to PNG for visual inspection.

Usage:
  pdf-png ID PAGES [--dpi 150]    e.g. pdf-png d01 5  or  pdf-png d01 1-4 --dpi 180
"""

import json
import os
import sys
from collections import Counter
from pathlib import Path

import pymupdf

HOME = Path(os.environ.get("EXTRACT_HOME", "/workspace"))
RAW = Path(os.environ.get("EXTRACT_RAW", "/data/raw"))
MAX_PNG = 6


def die(msg: str) -> None:
    sys.exit(f"pdf-png: {msg}")


def parse_pages(spec: str, count: int) -> list[int]:
    pages: list[int] = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        if not a.isdigit() or (b and not b.isdigit()):
            die(f"invalid page spec {spec!r}; use e.g. 5 or 1-4,7")
        pages.extend(range(int(a), int(b or a) + 1))
    if any(not 1 <= p <= count for p in pages):
        die(f"document has pages 1-{count}")
    return pages


def dominant_direction(page: pymupdf.Page) -> tuple[int, int]:
    weight: Counter[tuple[int, int]] = Counter()
    for block in page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for line in block.get("lines", []):
            key = (round(line["dir"][0]), round(line["dir"][1]))
            weight[key] += sum(len(s["text"]) for s in line["spans"])
    return weight.most_common(1)[0][0] if weight else (1, 0)


def main() -> None:
    args = sys.argv[1:]
    dpi = 150
    if "--dpi" in args:
        i = args.index("--dpi")
        if i + 1 >= len(args) or not args[i + 1].isdigit():
            die("--dpi expects an integer")
        dpi = min(max(int(args[i + 1]), 90), 220)
        args = args[:i] + args[i + 2 :]
    if len(args) != 2:
        die("usage: pdf-png ID PAGES [--dpi 150]")
    ident, spec = args
    docs = {d["id"]: d for d in json.loads((HOME / ".meta/docs.json").read_text())}
    if ident not in docs:
        die(f"unknown document {ident!r}; see docs.tsv")
    doc = pymupdf.open(RAW / f"{docs[ident]['sha256']}.pdf")
    pages = parse_pages(spec, len(doc))
    if len(pages) > MAX_PNG:
        die(f"render at most {MAX_PNG} pages at a time")
    out_dir = HOME / ".png"
    out_dir.mkdir(parents=True, exist_ok=True)
    rot_map = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}
    for n in pages:
        page = doc[n - 1]
        if len("".join(page.get_text().split())) >= 80:
            page.set_rotation(rot_map.get(dominant_direction(page), 0))
        out = out_dir / f"{ident}-p{n}.png"
        page.get_pixmap(dpi=dpi).save(out)
        print(f"{out} (dpi={dpi})")
    doc.close()


if __name__ == "__main__":
    main()
