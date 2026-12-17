# UK law in Stone

## Bulk scan on 13 December 2026 data

The [Lex export](https://lex.lab.i.ai.gov.uk/) supplied 220,109 legislation rows and 1,935,268 section rows across 629 files. Of 219,832 distinct legislation IDs, 172,911 had linked nonblank text. Some section IDs repeat. The export includes historical and EU material and lacks section files for 1996 and 2000–2004. It cannot establish current legal effect or complete coverage of UK law.

The scanner recognises one whole-clause form for orders with explicit commencement and cessation dates. It interprets the start as inclusive and the end as exclusive, ignoring amendments and other provisions. It passes the original date order to Stone, which checks that the period is nonempty and that the rule can apply. Independent batches contain up to 100 orders each.

Of 1,073 matched orders, 1,071 passed. Stone proved 5,361 queries and failed four, with none unknown. Each of the following orders failed both the ordering and reachability checks. Article 1 in each published PDF confirms the dates.

| Order | Commencement | Cessation |
| --- | --- | --- |
| [SSI 2015/355](https://www.legislation.gov.uk/ssi/2015/355/pdfs/ssi_20150355_en.pdf) | 1 November 2015 | 1 February 2015 |
| [SSI 2024/287](https://www.legislation.gov.uk/ssi/2024/287/pdfs/ssi_20240287_en.pdf) | 1 November 2024 | 1 February 2024 |

These are textual findings. No conclusion about validity, enforcement or later corrections follows from this check.

## Reproduce

Use Python 3.14 with an English date locale and Stone at the revision below. On a fresh checkout create the virtual environment with `python -m venv .venv` and run `.venv/bin/pip install -r requirements.txt`. The current workspace already has both tools.

```sh
./run download.py
./run corpus.py
./run -m unittest
```

The downloader caches about 1.46 GB and checks file sizes. Move data/ aside to start a new snapshot when the weekly manifest changes. Results may change. The scanner checks row counts against the manifest and writes the following local outputs under data/.

- `coverage.parquet` lists distinct catalogue IDs with section counts and checked and flagged periods. Zero checked periods means unassessed.
- `orders.csv` links each generated function key to its citation, dates, text and parent ID.
- `orders.stone` contains the generated models. `checks.log` contains batch diagnostics, with line numbers local to each batch.
- `findings.csv` lists reversed or empty periods confirmed by Stone. Findings are a successful scan outcome. Missing proofs, unknowns and unexpected errors stop the run.

Contains public sector information from legislation.gov.uk via Lex licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## Separate hand-written notice example

This example models the notice periods in [Employment Rights Act 1996, section 86(1) and (2)](https://www.legislation.gov.uk/ukpga/1996/18/section/86) for ordinary termination in Great Britain. The sample uses 90 completed months of continuous employment. Change `months` in `service.json` to another nonnegative integer.

```sh
.tools/stone test notice.stone
.tools/stone check notice.stone
.tools/stone run notice.stone employer_weeks --input service.json --trace
.tools/stone run notice.stone employee_weeks --input service.json --trace
```

The local executable uses [Stone at 73c8d52](https://github.com/remorses/stone-lang/tree/73c8d5241453683fe259b49b59fd16f7303e02eb) with dynamically linked Z3 5.4.1. On another machine, install Stone using the upstream build instructions and replace `.tools/stone` with `stone`.

The caller must establish employee status, continuity and applicability. Zero means the modelled subsection sets no minimum. Longer contractual terms, waiver, payment in lieu, fixed-term rules and circumstances allowing termination without notice are outside this example. The solver checks the encoded logic. It cannot verify that the translation captures the law.
