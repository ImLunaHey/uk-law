"""Sample missing Lex documents from legislation.gov.uk without modifying the scan."""
import csv
from datetime import datetime, timezone
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import duckdb

from download import DATA

SAMPLE = ("ukpga/1996/18", "uksi/2001/696", "ssi/2002/14", "eur/2020/1362", "ukpga/1996/24")
BASE = "https://www.legislation.gov.uk/"
IDS = "http://www.legislation.gov.uk/id/"
NS = "{http://www.legislation.gov.uk/namespaces/legislation}"


def provisions(raw, key):
    root = ET.fromstring(raw)
    parent = IDS + key
    if root.tag != NS + "Legislation" or root.get("IdURI", "").replace("https:", "http:") != parent:
        raise ValueError("Unexpected document identity")
    for container in root:
        if container.tag not in {NS + name for name in ("Primary", "Secondary", "EURetained")}:
            continue
        for body in container:
            if body.tag not in {NS + "Body", NS + "EUBody", NS + "Schedules"}:
                continue
            for node in body.iter():
                if node.tag not in {NS + "P1", NS + "Schedule", NS + "EUArticle"}:
                    continue
                identifier = node.get("IdURI", "").replace("https:", "http:")
                if not re.fullmatch(re.escape(parent) + r"/(?:(?:section|article|regulation|rule)/[^/]+|(?:schedule|annex)(?:/[^/]+)?)", identifier):
                    continue
                lines = [" ".join("".join(t.itertext()).split()) for t in node.iter(NS + "Text")]
                text = "\n".join(line for line in lines if line)
                if any(c.isalpha() for c in text):
                    yield {"legislation_id": parent, "id": identifier, "text": text,
                           "document_uri": root.get("DocumentURI"), "source": BASE + key + "/data.xml"}


def main():
    folder = DATA / "official-sample"
    folder.mkdir(exist_ok=True)
    missing = {key for key, in duckdb.execute(
        "select id from 'data/coverage.parquet' where with_text=0").fetchall()}
    results = []
    next_request = 0
    with (folder / "sections.jsonl").open("w") as out:
        for key in SAMPLE:
            if IDS + key not in missing:
                continue
            cache = folder / (key.replace("/", "-") + ".xml")
            try:
                if cache.exists():
                    raw = cache.read_bytes()
                else:
                    time.sleep(max(0, next_request - time.monotonic()))
                    req = Request(BASE + key + "/data.xml", headers={
                        "User-Agent": "UKLawScan/1.0 (+https://github.com/ImLunaHey/uk-law)"})
                    next_request = time.monotonic() + 5
                    with urlopen(req, timeout=90) as response:
                        raw = response.read()
                rows = list(provisions(raw, key))
                if not cache.exists():
                    cache.write_bytes(raw)
                fetched = datetime.fromtimestamp(cache.stat().st_mtime, timezone.utc).isoformat()
                for row in rows:
                    print(json.dumps({**row, "fetched_at": fetched}, ensure_ascii=False), file=out)
                results.append((key, "text" if rows else "no supported text", len(rows)))
            except (HTTPError, URLError, TimeoutError, ET.ParseError, ValueError) as exc:
                results.append((key, str(exc), 0))
                if isinstance(exc, HTTPError) and exc.code in (429, 503):
                    break
    with (folder / "results.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["document", "status", "rows"])
        writer.writerows(results)
    for result in results:
        print(*result)


if __name__ == "__main__":
    main()
