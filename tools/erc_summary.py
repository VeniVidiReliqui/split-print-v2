#!/usr/bin/env python3
"""Summarise a kicad-cli ERC json report:  erc_summary.py erc.json [max_per_type]"""
import collections, json, sys
d = json.load(open(sys.argv[1]))
n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
vs = [v for s in d.get("sheets", []) for v in s["violations"]]
print("ERC:", dict(collections.Counter((v["type"], v["severity"]) for v in vs)) or "no violations")
seen = collections.Counter()
for v in vs:
    seen[v["type"]] += 1
    if seen[v["type"]] <= n:
        print("  ", v["type"], "|", v["description"][:80], "|", " ; ".join(i["description"][:70] for i in v["items"]))
sys.exit(1 if vs else 0)
