"""Build the public report snapshot from a completed corpus scan."""
import csv
import json
from pathlib import Path
import re

import duckdb

from download import DATA


def rows(name):
    with (DATA / f"{name}.csv").open() as f:
        yield from csv.DictReader(f)


def main():
    manifest = json.loads((DATA / "manifest.json").read_text())
    patterns = json.loads((DATA / "patterns.json").read_text())
    coverage = dict(duckdb.sql("select id, title from 'data/coverage.parquet'").fetchall())
    reports = []
    def add(kind, source, evidence, related=""):
        path = source.split("legislation.gov.uk/id/")[-1]
        parent = re.split(r"/(?:section|article|regulation|schedule|part|rule|chapter|paragraph)/", path)[0]
        title = coverage.get("http://www.legislation.gov.uk/id/" + parent)
        reports.append([kind, path, title or parent, evidence, related])

    orders = {r["key"]: r for r in rows("orders")}
    for r in rows("findings"):
        item = orders[r["key"]]
        add("period", item["legislation_id"], item["source_text"], r["start"] + " / " + r["end"])
    for r in rows("numeric"):
        if r["result"] == "failed":
            add(r["pattern"], r["source"], " · ".join(filter(None, [r["first"], r["second"]])), r["assertion"])
    for r in rows("review"):
        if r["pattern"] == "competing_edits":
            add(r["pattern"], r["source"], r["evidence"] + " / " + r["detail"], r["related"] + " " + r["other_source"])
        else:
            add(r["pattern"], r["source"], r["evidence"], " ".join(filter(None, [r["related"], r["detail"]])))
    queries = sum(map(int, re.findall(r"^(\d+) queries:", (DATA / "checks.log").read_text(), re.M)))
    expected = sum(m.get("review", m.get("failed", 0)) for m in patterns.values())
    if len(reports) != expected + sum(1 for _ in rows("findings")) or not queries:
        raise ValueError("Incomplete scan. Run corpus.py first.")
    snapshot = {
        "date": manifest["export_date"],
        "records": {k: manifest["collections"][k]["total_records"] for k in
                    ("legislation", "legislation_section", "amendment")},
        "queries": queries + sum(m.get("queries", 0) for m in patterns.values()),
        "patterns": patterns, "orders": len(orders), "reports": reports
    }
    Path("apps/web/src/scan.json").write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")))
    print(len(reports), "report rows")


if __name__ == "__main__":
    main()
