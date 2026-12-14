#!/bin/sh
# Renders the pages of the originals that the films open, from the archive's copies of the PDFs.
# Usage: npm run originals -- <folder with <sha256>.pdf>
#   overview: page 2 of the decisions of 5 November 2026, Neuhausen am Rheinfall (neuhausen.ch)
#   ask: page 1 of Traktandum-4.pdf, Fischbach-Göslikon (fischbach-goeslikon.ch)
set -eu
mkdir -p public/overview public/ask
pdftoppm -r 200 -f 2 -l 2 -singlefile -jpeg \
  "$1/5134d6bf2f072cecb3be29bb6060518d65a005b2107172e1c041ccfc35cf578f.pdf" public/overview/original
pdftoppm -r 200 -f 1 -l 1 -singlefile -jpeg \
  "$1/9ba513a30aa0a49b525f80f72ef74c4cd993d92b829d6a5942741295c95dca1b.pdf" public/ask/original-1
