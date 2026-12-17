"""Verify Lex exports, check order dates and run additional pattern scans."""
import csv
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import tempfile

import duckdb
import patterns

from download import DATA

DAY = r"(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+) (\d{4})"
PERIOD = re.compile(r"This Order may be cited as the [^;]+? Order \d{4},? comes into force on "
                    + DAY + " and ceases to have effect on " + DAY + r"\.")
IDENTIFIER = re.compile(r"https?://www\.legislation\.gov\.uk/id/([a-z]+/\d+/\d+(?:/[a-z]+/\d+)?)")
STONE = Path(".tools/stone").resolve() if Path(".tools/stone").exists() else "stone"


def period(text):
    match = PERIOD.fullmatch(" ".join(text.split()))
    if not match:
        return None
    parts = match.groups()
    try:
        return tuple(date.strptime(" ".join(parts[i:i+3]), "%d %B %Y") for i in (0, 3))
    except ValueError:
        return None


def model(key, citation, start, end):
    first = f"date({start.year}, {start.month}, {start.day})"
    last = f"date({end.year}, {end.month}, {end.day})"
    return f'''# https://www.legislation.gov.uk/{citation}
def window_{key}(on: Date) -> Bool:
    rule "{citation}" if {first} <= on and on < {last}:
        return True
    rule "outside the stated dates" else:
        return False

@check
def ordered_{key}():
    assert {first} < {last}

'''


def check(rows):
    queries = proved = failed = 0
    findings = []
    with tempfile.TemporaryDirectory() as temp, (DATA / "checks.log").open("w") as log:
        path = Path(temp) / "orders.stone"
        for offset in range(0, len(rows), 100):
            batch = rows[offset:offset+100]
            path.write_text("".join(model(*row[:4]) for row in batch))
            result = subprocess.run([STONE, "check", path.name], cwd=temp,
                                    capture_output=True, text=True)
            output = result.stdout + result.stderr
            log.write(output)
            summary = re.search(r"(\d+) queries: (\d+) proved, (\d+) failed, 0 unknown", output)
            invalid = [row for row in batch if row[2] >= row[3]]
            if not summary or result.returncode not in (0, 1) or (
                    int(summary[3]) != 2 * len(invalid)
                    or int(summary[1]) != int(summary[2]) + int(summary[3])):
                raise RuntimeError(f"Inspect data/checks.log for batch starting at {offset}")
            for row in batch:
                key = row[0]
                if row in invalid:
                    if f"check `ordered_{key}` fails" not in output or f"of `window_{key}` can never win" not in output:
                        raise RuntimeError(f"Unexpected diagnostics for {key}")
                    findings.append(row[:4])
                elif f"proved: ordered_{key}\n" not in output:
                    raise RuntimeError(f"Missing result for {key}")
            queries += int(summary[1])
            proved += int(summary[2])
            failed += int(summary[3])
    with (DATA / "findings.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["key", "citation", "start", "end"])
        writer.writerows(findings)
    return queries, proved, failed


def main():
    manifest = json.loads((DATA / "manifest.json").read_text())
    db = duckdb.connect(config={"threads": 4})
    for name in ("legislation", "legislation_section", "amendment"):
        group = manifest["collections"][name]
        files = [str(DATA / f["name"]) for f in group["files"]]
        db.read_parquet(files).create_view(name)
        counts = dict(db.execute("select filename, count(*) from read_parquet(?, filename=true) group by 1", [files]).fetchall())
        if sum(counts.values()) != group["total_records"] or any(
                counts.get(str(DATA / f["name"]), 0) != f["records"] for f in group["files"]):
            raise ValueError(f"Row counts disagree with manifest for {name}")
    db.execute("""create temp table coverage as
        with docs as (select id, min(title) as title, min(type) as kind, min(year) as yr
                      from legislation group by id),
        sections as (select legislation_id, count(*) as section_rows,
                     count(*) filter (where length(trim(text)) > 0) as with_text
                     from legislation_section group by legislation_id)
        select docs.*, coalesce(section_rows,0) as section_rows, coalesce(with_text,0) as with_text
        from docs left join sections on docs.id = sections.legislation_id""")
    count, available = db.execute("select count(*), count(*) filter(where with_text>0) from coverage").fetchone()
    rows = []
    order_audit = []
    candidates = db.execute("""select distinct s.id, text, legislation_id, c.title, c.yr
        from legislation_section s join coverage c on c.id=s.legislation_id
        where text like '%ceases%effect%' and text like '%comes%force%' order by s.id, text, legislation_id""")
    for identifier, text, parent, title, year in candidates.fetchall():
        dates = period(text)
        source = IDENTIFIER.fullmatch(identifier or "")
        if dates and source:
            clause = " ".join(text.split())
            match = patterns.COMMENCEMENT.match(clause)
            context, reason = (patterns.classify(parent, identifier, clause, match, title, year)
                               if match else ("unknown_context", "unrecognised order citation"))
            owner = parent if context == "parent_legislation" else None
            order_audit.append([parent, identifier, clause, context, reason, "period", owner])
            if owner is None:
                continue
            rows.append((len(rows), source[1], *dates, text, parent))
    if not rows:
        raise ValueError("No periods recognised")
    with (DATA / "orders.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["key", "citation", "start", "end", "source_text", "legislation_id"])
        writer.writerows(rows)
    (DATA / "orders.stone").write_text("".join(model(*row[:4]) for row in rows))
    print(f"{count} distinct catalogue IDs, {available} with linked nonblank text", flush=True)
    print(f"{len(rows)} date pairs in {len(set(r[1] for r in rows))} citations", flush=True)
    queries, proved, failed = check(rows)
    db.execute("create temp table checked(parent varchar, flagged boolean)")
    db.executemany("insert into checked values (?, ?)", [(r[5], r[2] >= r[3]) for r in rows])
    patterns.scan(db, DATA, STONE, order_audit)
    db.read_csv(str(DATA / "numeric.csv"), all_varchar=True).create_view("numeric_results")
    db.execute("""copy (
        select coverage.*, coalesce(periods,0) as checked_periods,
               coalesce(flags,0) as flagged_periods,
            coalesce(numeric_checks,0) as numeric_checks, coalesce(numeric_flags,0) as numeric_flags
        from coverage left join (
            select parent, count(*) as periods, count(*) filter(where flagged) as flags
            from checked group by parent
        ) on coverage.id = parent
        left join (select legislation_id, count(*) as numeric_checks,
            count(*) filter(where result='failed') as numeric_flags
            from numeric_results group by legislation_id) on coverage.id = legislation_id
    ) to 'data/coverage.parquet' (format parquet)""")
    print(f"{queries} Stone queries, {proved} proved, {failed} failed")


if __name__ == "__main__":
    main()
