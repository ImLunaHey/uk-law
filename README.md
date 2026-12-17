# UK law in Stone

## Bulk scan on 13 December 2026 data

The [Lex export](https://lex.lab.i.ai.gov.uk/) supplied 220,109 legislation rows, 1,935,268 section rows and 2,628,441 amendment rows across 630 files. Of 219,832 distinct legislation IDs, 172,911 had linked nonblank text. Some section IDs repeat. The export includes historical and EU material and lacks section files for 1996 and 2000–2004. It cannot establish current legal effect or complete coverage of UK law.

Stone checked one or more clauses in 74,691 of the 172,911 catalogue documents with linked text (43.2%). Excluding documents reached solely through a year comparison leaves 39,220 (22.7%). The same catalogue and linked-text restriction gives 1,723 documents for the original checks. One additional historical ID in the original 1,724 was outside that denominator.

There are 98,220 documents with text but no Stone check, plus 46,921 catalogue IDs without linked text. Use the coverage file to prioritise unmodelled provisions by instrument type. Reaching every document would require filling source gaps and checking at least one meaningful clause in every remaining record. Measuring full provision coverage would also require a versioned provision inventory, independently reviewed rule translations, and explicit handling of definitions, amendments, jurisdiction, exceptions and discretion.

The original date check recognises one whole-clause form for orders with explicit commencement and cessation dates. It interprets the start as inclusive and the end as exclusive, checking the order citation against the catalogue before modelling the dates. It passes the original date order to Stone, which checks that the period is nonempty and that the rule can apply. Independent batches contain up to 100 orders each.

Of 1,072 matched orders, 1,070 passed. Stone proved 5,356 queries and failed four, with none unknown. Each of the following orders failed both the ordering and reachability checks. Article 1 in each published PDF confirms the dates.

| Order | Commencement | Cessation |
| --- | --- | --- |
| [SSI 2015/355](https://www.legislation.gov.uk/ssi/2015/355/pdfs/ssi_20150355_en.pdf) | 1 November 2015 | 1 February 2015 |
| [SSI 2024/287](https://www.legislation.gov.uk/ssi/2024/287/pdfs/ssi_20240287_en.pdf) | 1 November 2024 | 1 February 2024 |

These are textual findings. No conclusion about validity, enforcement or later corrections follows from this check.

## Additional checks

Each check recognises a specific form of wording or a relationship in the export. A match can concern historical text, different groups, an amendment quoting another instrument, or an incomplete record. Inspect the source before treating a match as a drafting problem.

### How context affects the checks

The scanner classifies wording before combining matches or generating assertions. A substitution or insertion can introduce a separately headed replacement provision. The scanner carries that instruction into the next heading and resets at the following one. Ordinary schedules remain eligible. Unidentified annex text, apparent quotations, replacement provisions and separate instrument headings are excluded from parent comparisons. Quoted terms in an alias definition are part of the match itself. Only the surrounding text determines whether the definition is quoted.

Reference and definition checks can follow a uniquely identified target Act. Unresolved references are recorded separately. For structured amendment records, the scanner verifies that each provision URL belongs to its recorded instrument before pairing edits. These checks cannot recover all missing context from flattened text.

### Stone results

| Assertion | Queries | Failed |
| --- | ---: | ---: |
| Stated start is on or after the recorded making or enactment date | 37,594 | 14 |
| Stated start year is at least the catalogue year when the full date is missing | 35,949 | 4 |
| Explicit period ends on or after its start | 2,916 | 0 |
| Whole-year age range is nonempty | 1,003 | 1 |
| Two distinct age bands in one text are disjoint | 578 | 42 |
| Earliest permitted day is no later than the last | 22 | 0 |

Before comparing a start date with parent metadata, the scanner classifies each matched clause. Only `parent_legislation` proceeds to Stone. The scanner flags separate instrument headings and conflicting citation years or instrument types as `embedded_legislation`, explicit insertion or substitution instructions as `amendment`, and ambiguous quotes or conflicting titles as `unknown_context`. An amending order can still set its own start. Annexes and schedules require a matching parent title. Outside attachments, the title heuristic allows minor differences with at least 80% shared distinct words relative to the longer word set and matching numbers. A truncated final year can be completed when the rest of the title and the catalogue year agree.

These rules apply before deduplication, regardless of whether the comparison would pass. They cannot reliably identify every quotation or mislinked section. Invalid dates and conflicting date metadata are skipped. Repeated dates within one instrument are checked once. A year-only check cannot detect a reversed date within that year. Earlier dates may reflect retrospective effect or source errors. See the [source review](source-review.md) for examples.

Period checks accept explicit forms such as “period from” and “beginning on”. Plain changes from one date to another can move a deadline earlier, so those are excluded.

The age checks read selected phrases such as “aged 16 or over and under 20” as lower-inclusive and upper-exclusive. They skip recognised fractions and months, and compare valid bands within a single text. A failed overlap check gives a witness age. Eligibility conditions outside the phrase and the structure of source tables are not modelled. The deadline check handles paired numeric day limits before or after a shared event. Calendar exceptions and separate triggering events are outside its scope.

### Text and metadata review

| Pattern | Extracted records | Review rows | Unindexed or ambiguous |
| --- | ---: | ---: | ---: |
| Explicit local references | 46,176 | 1,703 | 21,670 |
| Definition lookups within those references | 461 | 43 | 178 |
| Quoted definition aliases | 304 | 0 | — |
| Simple duties and prohibitions | 84,594 | 0 | — |
| Selected amendment effects | 139,163 | 51 | — |

- References resolve the top-level number of a section of this Act, regulation of these Regulations or article of this Order. Quoted wording is scoped to a uniquely matched Act named in the amendment instructions or heading when possible. Ambiguous quotations go to the unindexed list. This is a heuristic and does not resolve every amendment. A missing target may reflect gaps in Lex. Subsection numbers are ignored. Definition lookups check the target's presence only. These counts overlap with the reference check.
- A quoted alias such as “A” means “B” creates a directed edge. The scanner searches for paths back to the starting term within one instrument.
- Opposed duties require the same actor and action in simple must or shall sentences within one instrument, with one negated. Different wording, conditions, exceptions and priority rules require further analysis.
- Amendment pairs require the same amending instrument, target URL and provision label, with separate sources substituting and removing that target. Changes can be sequential, territorial or conditional. The export does not establish simultaneous effect.

## Reproduce

Use Python 3.14 with an English date locale and [Stone v0.1.0](https://github.com/remorses/stone-lang/releases/tag/v0.1.0). On a fresh checkout create the virtual environment with `python -m venv .venv` and run `.venv/bin/pip install -r requirements.txt`. The current workspace already has both tools.

```sh
./run download.py
./run corpus.py
./run -m unittest
```

The downloader caches about 2.07 GB and checks file sizes. Move data/ aside to start a new snapshot when the weekly manifest changes. Results may change. The scanner checks row counts against the manifest and writes the following local outputs under data/.

- `coverage.parquet` lists distinct catalogue IDs with section counts and checked and flagged periods. The original order checks use `checked_periods` and `flagged_periods`. Other Stone assertions use `numeric_checks` and `numeric_flags`.
- `orders.csv` links each generated function key to its citation, dates, text and parent ID.
- `orders.stone` contains the generated models. `checks.log` contains batch diagnostics, with line numbers local to each batch.
- `findings.csv` lists reversed or empty periods confirmed by Stone. Findings are a successful scan outcome. Missing proofs, unknowns and unexpected errors stop the run.

- `contexts.csv` records candidate wording and amendment records with the pattern, parent, source, inferred context, reason and resolved owner where available. For edits, the owner is the changed instrument. Age comparisons, duty pairs and alias cycles reuse their individual input classifications. These counts precede pairing, date validation and deduplication of checks.
- `patterns.json` summarises the additional checks. `numeric.csv` maps Stone keys to source IDs, phrases, assertions and outcomes. Age rows also carry a text hash to distinguish reused IDs. `patterns.stone` and `patterns.log` contain the generated assertions and solver output.
- `review.csv` lists textual candidates with supporting excerpts or amendment sources. `unindexed.csv` separates references without an indexed provision type or identifiable target document. These files are independent of the original order findings.

Contains public sector information from legislation.gov.uk via Lex licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## Separate hand-written notice example

This example models the notice periods in [Employment Rights Act 1996, section 86(1) and (2)](https://www.legislation.gov.uk/ukpga/1996/18/section/86) for ordinary termination in Great Britain. The sample uses 90 completed months of continuous employment. Change `months` in `service.json` to another nonnegative integer.

```sh
.tools/stone test notice.stone
.tools/stone check notice.stone
.tools/stone run notice.stone employer_weeks --input service.json --trace
.tools/stone run notice.stone employee_weeks --input service.json --trace
```

The local executable uses [Stone at 73c8d52](https://github.com/remorses/stone-lang/tree/73c8d5241453683fe259b49b59fd16f7303e02eb) with dynamically linked Z3 5.4.1. CI uses the checksum-verified Linux x86-64 release of Stone v0.1.0 with bundled Z3. On another machine, download the release for your platform, verify its SHA-256, and place the executable at `.tools/stone` or on your PATH as `stone`.

The caller must establish employee status, continuity and applicability. Zero means the modelled subsection sets no minimum. Longer contractual terms, waiver, payment in lieu, fixed-term rules and circumstances allowing termination without notice are outside this example. The solver checks the encoded logic. It cannot verify that the translation captures the law.

## Findings website

The Vite and React site uses strict TypeScript. Run `pnpm typecheck` in `apps/web` to check the application, Vite configuration and Playwright tests. The production build runs this check automatically.

The static site includes a snapshot of review rows, failed numerical checks and flagged orders. It runs locally without a database or server. Open `apps/web/dist/index.html` after building.

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm build
pnpm exec playwright install chromium
pnpm test
```

Use `pnpm dev` for local development. The browser tests use the production build and optionally accept a Chromium executable via `CHROME_BIN`. To update the committed snapshot after a new scan, run `./run export_web.py` from the repository root and rebuild. CSV downloads include every row matching the current search and type filter. Source links use Lex identifiers, which can be incomplete for historical records.

## Publishing and contributing

[GitHub Pages](https://imlunahey.github.io/uk-law/) publishes the checked-in scan snapshot. Every push to `main` builds the Vite and React site, runs the Playwright tests, and deploys only `apps/web/dist` if the website checks pass. Pull requests run the same checks without publishing. To redeploy, run the Website workflow on `main`. The ChatGPT Sites copy is independently hosted.

Use [Conventional Commits](https://www.conventionalcommits.org/) for the PR title and every commit title. For example, `feat(web): add a date filter` and `fix: handle incomplete references` are valid. The workflow accepts build, chore, ci, docs, feat, fix, perf, refactor, revert, style and test. Scope and the breaking-change marker are optional. Rebase to update your branch without introducing automatic merge titles.

## Official XML sample

After running the Lex scan, use `./run official_sample.py` to try five fixed missing IDs against [legislation.gov.uk XML](https://www.legislation.gov.uk/developer/formats/xml). Only IDs still lacking linked text are requested. Requests start at least five seconds apart. Successful XML responses are cached under `data/official-sample/`. Run the same command again to retry failures. The script stops on HTTP 429 or 503.

The sample checks the document identifier and extracts text from supported top-level provisions, schedules and annexes. It omits metadata, explanatory notes, historical alternatives, formatting and some tables. The original XML remains available for verification. A successful extraction does not guarantee a complete document. The default XML may be revised or as made and can differ in date from the Lex snapshot.

`results.csv` lists document outcomes. `sections.jsonl` contains provision IDs, flattened text, source URLs, returned document URIs and retrieval times. Neither file changes the main scan, reported coverage or website.

### Review status

The site opens on confirmed textual discrepancies. Unverified collects unresolved cases, possible context mistakes and any newly scanned rows awaiting review. All flags includes the complete automated report. Download CSV exports the active view with filters and sorting applied, including the review notes and links.

The [review data](apps/web/src/audit.json) is specific to the export date. Each key is a JSON array of the pattern, citation path, evidence and detail, so changing the order of rows cannot transfer a decision. A new snapshot or changed evidence defaults to unreviewed. When there are no confirmations the site opens on Unverified. See the [source review](source-review.md) for scope and examples.
