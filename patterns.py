"""Extract bounded patterns. Keep textual candidates separate from solver results."""
from collections import defaultdict
import csv
from datetime import date
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import tempfile

# Match only explicit local references. External references need a different index.
LOCAL = r'\b(section|regulation|article) ([0-9]+[a-z]*)(?:\([0-9a-z]+\))* of (this Act|these Regulations|this Order)\b'
DEFINITION = r'[“"]([^“”"\n]{1,80})[”"] (?:has the meaning given (?:to it )?(?:by|in)|is defined in) '
ALIAS = r'(?i)[“"]([a-z -]{1,60})[”"] means (?:the )?[“"]([a-z -]{1,60})[”"]\s*(?:[;.]|$)'
DUTY = (r'(?im)(?:^|[.!?]\s+)[ \t]*(?:\(?[a-z0-9]+\)\s*)?'
        r'((?:the|an?) [a-z -]{1,50}) (must|shall) (not )?([a-z][a-z -]{2,100})\b(?:[.]|$)')
AGE = (r'(?i)\b(?:aged |age |age of |attained the age of )([0-9]{1,3})(?: years?)?'
       r'(?: or (?:over|more|above))? (?:and|but) (?:under |below |less than |has not attained )'
       r'(?:the age of )?([0-9]{1,3})\b([½¼¾⅓⅔⅛]|[.,][0-9]|\s+[0-9]+/|'
       r'(?: years?)? (?:and )?[0-9]+ months?| months?|\s+[½¼¾])?')
DAYS = (r'(?i)\bnot (earlier|less) than ([0-9]+)(?: days?)? (?:and|but) (?:ending )?'
        r'not (later|more) than ([0-9]+) days? (after|before)\b')


def extract(db, table, pattern, names, prefilter, content="text"):
    # Only trusted, static table/column names enter SQL. Keep the exact matched text.
    db.execute(f"""create temp table {table} as
        select distinct legislation_id as parent, id as source, m.*
        from (select legislation_id, id, unnest(regexp_extract_all({content}, ?, ?)) as m
              from legislation_section where {prefilter})""",
               [f"({pattern})", ["quote", *names]])


HEADING = re.compile(r"(?im)^Section [^\n*]+\*\*([^*\n]+)\*\*")
AMENDED_ACT = re.compile(
    r"(?im)^(?:\d+\)\s*)?(?:the )?([^\n;]{1,150}? Act \d{4})"
    r"(?: \([^)]*\))? is (?:modified|amended) as follows"
)
QUOTED = re.compile(r'“[^”]*”|"[^"]*"')
REFERENCE = re.compile(f"({DEFINITION})?({LOCAL})", re.I)


def reference_rows(db):
    titles = dict(db.execute("""
        select lower(title), min(id) from legislation
        where title is not null group by lower(title) having count(distinct id)=1
    """).fetchall())
    rows = db.execute("""
        select legislation_id, id, text from legislation_section
        where regexp_matches(text, ?, 'i')
    """, [LOCAL])
    while batch := rows.fetchmany(500):
        for parent, source, text in batch:
            # A schedule may amend several Acts. Stop carrying context at each heading.
            for block in re.split(r"(?im)(?=^Section [^\n*]+\*\*)", text):
                heading = HEADING.match(block)
                amendments = list(AMENDED_ACT.finditer(block))
                title = heading[1] if heading else ""
                amendment_index = 0
                quotes = list(QUOTED.finditer(block))
                for ref in REFERENCE.finditer(block):
                    while amendment_index < len(amendments) and amendments[amendment_index].end() <= ref.start():
                        title = amendments[amendment_index][1]
                        amendment_index += 1
                    prefix, _, quote, kind, num, scope = ref.groups()
                    owner = parent
                    if any(q.start() < ref.start(3) < q.end() for q in quotes):
                        # Quoted wording can belong to a different instrument.
                        owner = titles.get(title.strip().lower()) if scope.lower() == "this act" else None
                    yield owner, source, quote, kind, num, scope, ref[0] if prefix else None


def references(db):
    records = list(reference_rows(db))
    columns = list(map(list, zip(*records))) if records else [[] for _ in range(7)]
    db.execute("""create temp table refs as
        select distinct unnest(?::varchar[]) as parent, unnest(?::varchar[]) as source,
        unnest(?::varchar[]) as quote, unnest(?::varchar[]) as kind, unnest(?::varchar[]) as num,
        unnest(?::varchar[]) as scope, unnest(?::varchar[]) as definition""", columns)
    db.execute("""create temp table definitions as
        select distinct parent, source, definition as quote, kind, num, scope
        from refs where definition is not null""")
    db.execute("""create temp table targets as
        select distinct legislation_id as parent, lower(id) as target
        from legislation_section where starts_with(id, legislation_id || '/')""")
    for table in ("refs", "definitions"):
        db.execute(f"""create temp table {table}_checked as
            with named as (
              select distinct parent, source, quote, kind, parent || '/' || lower(kind) || '/' || upper(num) as target
              from {table} where (lower(kind), lower(scope)) in
                (('section','this act'),('regulation','these regulations'),('article','this order')))
            select named.*, t.target is null as missing
            from named left join targets t on named.parent=t.parent and lower(named.target)=t.target""")
        yield table, db.execute(f"select count(*) from {table}_checked").fetchone()[0], db.execute(
            f"""select source, quote, target,
                  case when exists (select 1 from targets t where t.parent=c.parent and
                    starts_with(t.target,lower(c.parent || '/' || c.kind || '/')))
                  then 'target absent' else 'no index for this provision type' end
                from {table}_checked c where missing order by all""").fetchall()


def cycles(edges):
    """Return alias edges that can reach their own starting term."""
    graph = defaultdict(set)
    for term, other, source, quote in edges:
        graph[term].add(other)
    for term, other, source, quote in edges:
        seen = set()
        pending = [(other, [term, other])]
        while pending:
            node, path = pending.pop()
            if node == term:
                yield source, quote, " -> ".join(path)
                break
            if node not in seen:
                seen.add(node)
                pending.extend((child, path + [child]) for child in sorted(graph[node]))


def textual(db):
    yield from references(db)
    extract(db, "aliases", ALIAS, ["term", "other"], "text like '% means %'")
    grouped = defaultdict(list)
    for parent, term, other, source, quote in db.execute(
            "select parent, lower(term), lower(other), source, quote from aliases order by all").fetchall():
        grouped[parent].append((term, other, source, quote))
    yield "alias_cycle", sum(map(len, grouped.values())), [
        hit for group in grouped.values() for hit in cycles(group)]

    extract(db, "duties", DUTY, ["actor", "modal", "negative", "action"],
            "regexp_matches(text, ' (must|shall) ', 'i')", "replace(text, '. ', '.' || chr(10))")
    pairs = db.execute("""select distinct a.source, trim(a.quote), b.source, trim(b.quote)
        from duties a join duties b on a.parent=b.parent and lower(a.actor)=lower(b.actor)
        and lower(a.action)=lower(b.action) where coalesce(a.negative,'')='' and b.negative<>''
        order by all""").fetchall()
    yield "opposed_duties", db.execute("select count(*) from duties").fetchone()[0], pairs

    db.execute("""create temp table edits as
        select distinct replace(changed_provision_url,'http:', 'https:') as target,
               changed_provision as label, replace(affecting_provision_url,'http:', 'https:') as source,
               affecting_legislation as instrument, type_of_effect as effect
        from amendment where type_of_effect in ('repealed','revoked','omitted','substituted')
        and changed_provision_url is not null and affecting_provision_url is not null
        and starts_with(replace(changed_provision_url,'http:', 'https:'), replace(changed_url,'http:', 'https:') || '/')""")
    hits = db.execute("""select a.target, a.label || ' ' || a.effect, a.source, b.effect, b.source
        from edits a join edits b using(target,instrument,label)
        where a.effect='substituted' and b.effect<>'substituted' and a.source<>b.source
        order by all""").fetchall()
    yield "competing_edits", db.execute("select count(*) from edits").fetchone()[0], hits


# Only direct statements about the instrument itself. Do not infer a start
# from references to another instrument or from deemed commencement.
DATE_TEXT = (r"(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?"
             r"([A-Za-z]+),?\s+(\d{4})\b")
COMMENCEMENT = re.compile(
    r"(?im)^[ \t]*(?:(?:\(\d+\)|\d+[.) —–-])[. \t—–-]*){0,2}"
    r"(?:This (?:Order|Act|Scheme|Instrument|Warrant|Regulation|Directive|Decision)"
    r"|These (?:Rules|Regulations|Directions|Byelaws))"
    r"(?:,?\s+(?:which\s+)?may be cited as [^;]{1,400}?\b(?P<cited>\d{4})[”\"]?,?"
    r"(?:\s+and)?(?:\s+(?:they|it))?)?"
    r"\s+(?:(?:shall|will)\s+)?(?:comes?|enter) into (?:force|operation) on\s+"
    + DATE_TEXT + r"(?=\s*(?:[.]|$|and ceases to have effect))"
)
PERIOD_TEXT = re.compile(
    r"(?i)\b(?:period from|beginning on|starting on|commencing on)\s+" + DATE_TEXT
    + r"\s+(?:to|until|and ending (?:on|with)|and expiring on)\s+" + DATE_TEXT
)


def parse_date(parts):
    return date.strptime(" ".join(parts), "%d %B %Y")


def literal(day):
    return f"date({day.year}, {day.month}, {day.day})"


def date_ranges(db):
    matches = db.execute("""
        select legislation_id, id, text from legislation_section
        where regexp_matches(text, '(from|beginning on|starting on|commencing on) (the )?[0-9]', 'i')
        order by legislation_id, id, text
    """)
    seen = set()
    while batch := matches.fetchmany(1000):
        for parent, source, text in batch:
            for match in PERIOD_TEXT.finditer(text):
                try:
                    first = parse_date(match.groups()[:3])
                    last = parse_date(match.groups()[3:])
                except ValueError:
                    continue
                key = (parent, source, first, last)
                if key not in seen:
                    seen.add(key)
                    yield ("date_range", parent, source, "", match[0], "", "",
                           f"{literal(first)} <= {literal(last)}")


# These rules only govern assertions comparing a clause to its parent metadata.
# The result of the date comparison is deliberately unavailable to the classifier.
INSTRUMENT = re.compile(r"\b(?:this|these)\s+([a-z]+)", re.I)
EMBEDDED = re.compile(
    r"\b(?:draft|proposal for|text of the|reproduction of the)\s+(?:a\s+)?"
    r"(?:decision|regulation|directive|act|order)\b|\bfederal act on\b|"
    r"\b(?:nationalrat|parliament of [\w ]+) has decreed\b", re.I)
AMENDMENT = re.compile(
    r"\b(?:substitute|insert|replace(?:d by)?|substituted by|inserted)\s*"
    r"(?:the following(?: (?:section|article|paragraph|regulation))?)?\s*[:—–-]?\s*[“\"]?\s*$", re.I)


def title_words(value):
    return re.findall(r"[a-z0-9]+", re.sub(r"^(?:the|a)\s+", "", value.lower().strip()))


def classify(parent, source, text, match, title, year):
    before = text[:match.start()]
    if AMENDMENT.search(before[-250:]):
        return "amendment", "substitution or insertion instruction"
    if EMBEDDED.search(before):
        return "embedded_legislation", "separate instrument heading"
    if match["cited"] and year and int(match["cited"]) != year:
        return "embedded_legislation", "citation year differs from parent"
    form = INSTRUMENT.search(match[0])[1].lower().rstrip("s")
    family = parent.split("/id/")[-1].split("/")[0]
    expected = {"eudn": "decision", "eur": "regulation", "eudr": "directive",
                "ukpga": "act", "ukla": "act", "asp": "act", "asc": "act",
                "nia": "act", "anaw": "act"}.get(family)
    if expected and form != expected:
        return "embedded_legislation", "instrument type differs from parent"
    # An amending instrument's own commencement is still a parent clause.
    if before.count("“") > before.count("”") or before.count('"') % 2:
        return "unknown_context", "possible quotation"
    named = re.search(r"may be cited as\s+", match[0], re.I) if match["cited"] else None
    identified = False
    if title and named:
        words = title_words(match[0][named.end():match.end("cited") - match.start()])
        catalog = title_words(title)
        # Some catalogue titles end partway through the year (e.g. "Order 2").
        if (year and catalog and catalog[:-1] == words[:-1]
                and words[-1] == str(year) and str(year).startswith(catalog[-1])):
            catalog[-1] = str(year)
        identified = words == catalog
        # Even near-identical names can distinguish numbered instruments.
        numbers = [word for word in words if word.isdigit()]
        catalog_numbers = [word for word in catalog if word.isdigit()]
        overlap = len(set(words) & set(catalog)) / max(len(set(words)), len(set(catalog)))
        if not identified and (numbers != catalog_numbers or overlap < 0.8):
            return "unknown_context", "citation and catalogue titles disagree"
    if re.search(r"/(?:annex|schedule)(?:/|$)", source, re.I) and not identified:
        return "unknown_context", "attachment with no matching parent citation"
    if not named and title and not expected:
        forms = re.findall(r"\b(order|regulation|rule|scheme|direction|warrant|byelaw)s?\b", title, re.I)
        if forms and forms[-1].lower() != form:
            return "unknown_context", "instrument type conflicts with title"
    return "parent_legislation", "direct commencement clause"


def commencement(db, audit=None):
    # Use only unambiguous catalogue metadata. Keep exact and year-only
    # comparisons separate so a year match never implies a day-level proof.
    clauses = db.execute("""
        with dates as (
            select id, min(try_cast(enactment_date as date)) as made, min(year) as yr, min(title) as title
            from legislation group by id
            having count(distinct enactment_date) <= 1 and count(distinct year) <= 1
        )
        select distinct s.legislation_id, s.id, s.text, d.made, d.yr, d.title
        from legislation_section s join dates d on s.legislation_id=d.id
        where regexp_matches(s.text, '(comes?|enter) into (force|operation) on ', 'i')
        order by s.legislation_id, s.id, s.text
    """)
    seen = set()
    for parent, source, text, made, year, title in clauses.fetchall():
        for match in COMMENCEMENT.finditer(text):
            context, reason = classify(parent, source, text, match, title, year)
            if audit is not None:
                audit.writerow([parent, source, match[0].strip(), context, reason])
            if context != "parent_legislation":
                continue
            try:
                start = parse_date(match.groups()[1:])
            except ValueError:
                continue
            if (parent, start) in seen:
                continue
            seen.add((parent, start))
            if made:
                name = "commencement"
                label = made.isoformat()
                expr = f"{literal(made)} <= {literal(start)}"
            elif year and 1000 <= year <= 9999:
                name = "commencement_year"
                label = str(year)
                expr = f"{year} <= {start.year}"
            else:
                continue
            yield name, parent, source, "", match[0].strip(), f"Lex document date: {label}", "", expr


def numeric(db):
    # Many historic records reuse the parent ID for multiple section rows.
    # Keep comparisons inside the same source text, even with a reused ID.
    db.execute("""create temp table ages as
        select distinct legislation_id as parent, id as source, fingerprint, m.*
        from (select legislation_id, id, md5(text) as fingerprint,
                     unnest(regexp_extract_all(text, ?, ['quote','lo','hi','fraction'])) as m
              from legislation_section where regexp_matches(text, 'age', 'i'))""", [f"({AGE})"])
    extract(db, "days", DAYS, ["first_word", "lo", "second_word", "hi", "direction"], "regexp_matches(text,'not .*than [0-9]','i')")
    groups = defaultdict(dict)
    for parent, source, fingerprint, quote, lo, hi in db.execute(
            "select * exclude(fraction) from ages where coalesce(fraction,'')='' order by all").fetchall():
        groups[parent, source, fingerprint][int(lo), int(hi)] = quote
    for (parent, source, fingerprint), bands in groups.items():
        for (lo, hi), quote in bands.items():
            yield "age_bounds", parent, source, fingerprint, quote, "", "", f"{lo} < {hi}"
        for ((a, b), left), ((c, d), right) in combinations(bands.items(), 2):
            if a < b and c < d:
                yield ("age_overlap", parent, source, fingerprint, left, right, "age: Int",
                       f"not (age >= {a} and age < {b} and age >= {c} and age < {d})")
    for parent, source, quote, first, low, second, high, direction in db.execute(
            "select * from days order by all").fetchall():
        if (first.lower(), second.lower()) not in {("earlier", "later"), ("less", "more")}:
            continue
        if first.lower() == "earlier" and direction.lower() == "before":
            low, high = high, low
        yield "deadline", parent, source, "", quote, "", "", f"{int(low)} <= {int(high)}"


def solve(stone, folder, models):
    failed = set()
    with tempfile.TemporaryDirectory() as temp, (folder / "patterns.log").open("w") as log:
        for offset in range(0, len(models), 100):
            batch = models[offset:offset+100]
            path = Path(temp) / "patterns.stone"
            path.write_text("".join(batch))
            result = subprocess.run([stone, "check", path.name], cwd=temp, capture_output=True, text=True)
            output = result.stdout + result.stderr
            log.write(output)
            good = re.findall(r"^proved: p_(\d+)$", output, re.M)
            bad = re.findall(r"\[check-failed\] Error: check `p_(\d+)` fails", output)
            expected = f"{len(batch)} queries: {len(good)} proved, {len(bad)} failed, 0 unknown"
            if (result.returncode != int(bool(bad)) or expected not in output
                    or sorted(map(int, good + bad)) != list(range(offset, offset + len(batch)))):
                raise RuntimeError(f"Unexpected Stone output at {offset}. See patterns.log")
            failed.update(map(int, bad))
    return failed


def scan(db, folder, stone):
    stats = {}
    with (folder / "review.csv").open("w") as out, (folder / "unindexed.csv").open("w") as skipped:
        missing = csv.writer(skipped)
        missing.writerow(["pattern", "source", "evidence", "target"])
        writer = csv.writer(out)
        writer.writerow(["pattern", "source", "evidence", "related", "detail", "other_source"])
        for name, total, hits in textual(db):
            unindexed = 0
            for hit in hits:
                if name in ("refs", "definitions") and hit[3] == "no index for this provision type":
                    missing.writerow([name, *hit[:3]])
                    unindexed += 1
                    continue
                writer.writerow([name, *hit, *([""] * (5 - len(hit)))])
            stats[name] = {"extracted": total, "review": len(hits) - unindexed}
            if name in ("refs", "definitions"):
                stats[name]["unindexed"] = unindexed
            print(name, stats[name], flush=True)

    for name in ("age_bounds", "age_overlap", "deadline", "commencement", "commencement_year", "date_range"):
        stats[name] = {"queries": 0, "failed": 0}
    rows = list(numeric(db))
    with (folder / "contexts.csv").open("w") as out:
        audit = csv.writer(out)
        audit.writerow(["legislation_id", "source", "clause", "context", "reason"])
        rows.extend(commencement(db, audit))
    rows.extend(date_ranges(db))
    models = [f"@check\ndef p_{i}({args}):\n    assert {expr}\n\n"
              for i, (*_, args, expr) in enumerate(rows)]
    (folder / "patterns.stone").write_text("".join(models))
    failed = solve(stone, folder, models)
    with (folder / "numeric.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["key", "pattern", "legislation_id", "source", "text_md5", "first", "second", "assertion", "result"])
        for i, (name, parent, source, fingerprint, first, second, args, expr) in enumerate(rows):
            writer.writerow([f"p_{i}", name, parent, source, fingerprint, first, second, expr, "failed" if i in failed else "proved"])
            metric = stats[name]
            metric["queries"] += 1
            metric["failed"] += i in failed
    (folder / "patterns.json").write_text(json.dumps(stats, indent=2) + "\n")
    print({k: v for k, v in stats.items() if "queries" in v})
    return stats
