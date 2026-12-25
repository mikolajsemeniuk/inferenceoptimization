#!/bin/bash
# Download arXiv PDFs and convert to text. Usage: fetch.sh id1 id2 ...
D=/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-gaps
for id in "$@"; do
  if [ ! -s "$D/txt/$id.txt" ]; then
    curl -s -L -m 90 -A "lit-sweep/1.0" -o "$D/pdf/$id.pdf" "https://arxiv.org/pdf/$id" || echo "curl failed $id"
    if file "$D/pdf/$id.pdf" | grep -q PDF; then pdftotext -layout "$D/pdf/$id.pdf" "$D/txt/$id.txt" 2>/dev/null; else echo "not a pdf: $id"; fi
    sleep 3
  fi
  [ -s "$D/txt/$id.txt" ] && echo "ok $id $(wc -l < "$D/txt/$id.txt")" || echo "FAILED $id"
done
