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
    catalog, linked = duckdb.execute("""
        select count(*), count(*) filter (where with_text > 0) from 'data/coverage.parquet'
    """).fetchone()
    sections = [str(DATA / file["name"]) for file in manifest["collections"]["legislation_section"]["files"]]
    checked, beyond_year = duckdb.execute("""
        select count(*), count(*) filter (where checked_periods > 0 or id in (
            select legislation_id from 'data/numeric.csv' where pattern != 'commencement_year'
        ))
        from 'data/coverage.parquet'
        where with_text > 0 and numeric_checks + checked_periods > 0
    """).fetchone()
    coverage = {key: (title, stamp or "") for key, title, stamp in duckdb.execute("""
        with docs as (
            select id, try_cast(enactment_date as date) as made, year
            from 'data/legislation.parquet'
        )
        select c.id, c.title, coalesce(
            cast(min(made) filter (where made between date '1000-01-01' and ?::date) as varchar),
            cast(min(year) filter (where year between 1000 and year(?::date)) as varchar))
        from 'data/coverage.parquet' c join docs using (id) group by c.id, c.title
    """, [manifest["export_date"]]*2).fetchall()}
    section_years = dict(duckdb.execute("""
        select legislation_id, cast(min(legislation_year) as varchar)
        from read_parquet(?) where legislation_year between 1000 and year(?::date)
        group by legislation_id having count(distinct legislation_year) = 1
    """, [sections, manifest["export_date"]]).fetchall())
    reports = []
    def add(kind, source, evidence, related=""):
        path = source.split("legislation.gov.uk/id/")[-1]
        parent = re.split(r"/(?:section|article|regulation|schedule|part|rule|chapter|paragraph)/", path)[0]
        key = "http://www.legislation.gov.uk/id/" + parent
        title, stamp = coverage.get(key, (None, ""))
        stamp = stamp or section_years.get(key, "")
        if not stamp and (match := re.match(r"^[a-z]+/(\d{4})/", parent)):
            stamp = match[1] if "1000" <= match[1] <= manifest["export_date"][:4] else ""
        reports.append([kind, path, title or parent, evidence, related, stamp])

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
        "coverage": {"catalog": catalog, "linked": linked, "checked": checked, "beyondYear": beyond_year},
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
