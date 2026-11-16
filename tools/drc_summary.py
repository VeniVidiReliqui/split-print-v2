#!/usr/bin/env python3
"""Summarise a kicad-cli DRC json report:  drc_summary.py drc.json [max_per_type]"""
import collections, json, sys
d = json.load(open(sys.argv[1]))
n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
c = collections.Counter((v["type"], v["severity"]) for v in d["violations"])
print("violations:", dict(c) or "none", "| unconnected:", len(d.get("unconnected_items", [])))
seen = collections.Counter()
for v in d["violations"]:
    seen[v["type"]] += 1
    if seen[v["type"]] <= n:
        print("  ", v["type"], "|", v["description"][:90], "|",
              " ; ".join(i["description"][:60] + " @(%.2f,%.2f)" % (i["pos"]["x"], i["pos"]["y"]) for i in v["items"]))
for u in d.get("unconnected_items", [])[:n * 3]:
    print("   UNCONNECTED", " ; ".join(i["description"][:60] + " @(%.2f,%.2f)" % (i["pos"]["x"], i["pos"]["y"]) for i in u["items"]))
