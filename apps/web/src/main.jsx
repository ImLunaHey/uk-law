import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Scale,
  Download,
  Search,
  ChevronDown,
  ChevronRight,
  ChevronLeft,
  ArrowUpRight,
  CalendarDays,
  SlidersHorizontal,
} from "lucide-react";
import "@fontsource/source-serif-4/latin-600.css";
import "./style.css";
import Parliament from "./Parliament";
import data from "./scan.json";

const categories = {
  period: [
    "Reversed dates",
    "The order states a cessation date on or before its start date. Check the published text and any corrections.",
  ],
  age_overlap: [
    "Age overlap",
    "Two age ranges share at least one whole year. They may apply to different groups.",
  ],
  age_bounds: [
    "Empty age range",
    "No whole-year age satisfies these bounds. Check the source layout and wording.",
  ],
  refs: [
    "Missing reference",
    "The target number is absent from the available index for this provision type. The dataset may be incomplete.",
  ],
  definitions: [
    "Missing definition",
    "The provision cited for this definition could not be located in the index.",
  ],
  competing_edits: [
    "Competing edits",
    "The same instrument both substitutes and removes this target. The changes may apply at different times or in different places.",
  ],
  opposed_duties: [
    "Opposing duties",
    "The same actor and action appear with both a duty and a prohibition.",
  ],
  alias_cycle: [
    "Definition cycle",
    "Following a chain of quoted aliases leads back to the original term.",
  ],
  deadline: ["Deadline window", "The day limits leave no available day."],
};
const format = (n) => n.toLocaleString("en-GB");
const date = (s) =>
  new Date(s).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const sourceUrl = (path) =>
  "https://www.legislation.gov.uk/" + path.split("/").map(encodeURIComponent).join("/");
const pagesize = 10;
const reports = data.reports.map(([kind, path, title, quote, detail], id) => {
  const citation = path
    .replace(
      /^([a-z]+)\/(\d{4})\/(\d+)/,
      (_, prefix, year, n) => prefix.toUpperCase() + " " + year + "/" + n,
    )
    .replace(/\/(section|schedule|article|regulation)\//, " · $1 ");
  return {
    kind,
    path,
    title,
    quote,
    detail,
    id,
    citation,
    search: [path, title, quote, detail, citation, categories[kind][0]].join(" ").toLowerCase(),
  };
});
function download(rows) {
  const escape = (value) =>
    '"' + (/^[=+@-]/.test(value) ? "'" : "") + value.replaceAll('"', '""') + '"';
  const csv = [
    ["Pattern", "Legislation", "Citation", "Evidence", "Detail", "Source"],
    ...rows.map((r) => [
      categories[r.kind][0],
      r.title,
      r.citation,
      r.quote,
      r.detail,
      sourceUrl(r.path),
    ]),
  ]
    .map((row) => row.map(escape).join(","))
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
  a.download = "uk-law-scan-" + data.date + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function Finding({ row }) {
  const { kind, path, title, quote, detail, citation } = row;
  const [label, description] = categories[kind];
  const [open, setOpen] = useState(false);
  const period = kind === "period";
  const numeric = ["age_bounds", "age_overlap", "deadline"].includes(kind);
  return (
    <li>
      <button className="entry columns" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="min-w-0">
          <span className={open ? "block" : "line-clamp-2"}>{title}</span>
          <span className="citation">{citation}</span>
        </span>
        <span className={"tag " + kind}>{label}</span>
        <span className="evidence">
          {period ? (
            <>
              Starts {date(detail.split(" / ")[0])} <br />
              Ends {date(detail.split(" / ")[1])}
            </>
          ) : (
            quote
          )}
        </span>
        <ChevronDown className={open ? "rotate-180" : ""} size={18} />
      </button>
      {open && (
        <div className="detail">
          <p>{description}</p>
          {period && <blockquote>{quote}</blockquote>}
          {numeric && <code>assert {detail}</code>}
          {kind === "competing_edits" ? (
            <div className="flex flex-wrap gap-6">
              {detail.split(" ").map((url, i) => (
                <a key={url} href={url} target="_blank" rel="noreferrer">
                  Amending provision {i + 1} ↗
                </a>
              ))}
            </div>
          ) : (
            !numeric && !period && <p className="break-all">{detail}</p>
          )}
          <a href={sourceUrl(path)} target="_blank" rel="noreferrer">
            View on legislation.gov.uk <ArrowUpRight size={16} />
          </a>
        </div>
      )}
    </li>
  );
}
function Method() {
  return (
    <section className="method">
      <h2>How the scan works</h2>
      <p>
        We searched the <a href="https://lex.lab.i.ai.gov.uk/">Lex legislation export</a> from{" "}
        {date(data.date)} for recurring phrases and references. The snapshot includes historical
        material and EU instruments. Some years and provisions are missing.
      </p>
      <p>
        <a href="https://github.com/remorses/stone-lang">Stone</a> checks dates, whole-year age
        ranges and deadlines. The other checks compare references, wording and amendment records. A
        finding is a prompt to inspect the source. It does not establish a legal error.
      </p>
      <table>
        <thead>
          <tr>
            <th>Check</th>
            <th>Examined</th>
            <th>Flagged</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(categories).map(([kind, [label]]) => {
            const m = data.patterns[kind];
            return (
              <tr key={kind}>
                <td>{label}</td>
                <td>{format(m?.queries ?? m?.extracted ?? data.orders)}</td>
                <td>{format(reports.filter((r) => r.kind === kind).length)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        Counts include individual clauses, pairs and references. Definition lookups can also appear
        as missing references. The list excludes {format(data.patterns.refs.unindexed)} references
        without an index for that provision type. The order check runs several solver queries per
        order.
      </p>
    </section>
  );
}
function App() {
  const [method, setMethod] = useState(location.hash === "#methodology");
  React.useEffect(() => {
    const change = () => setMethod(location.hash === "#methodology");
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const [term, setTerm] = useState("");
  const [type, setType] = useState("");
  const [page, setPage] = useState(0);
  const query = term.trim().toLowerCase();
  const items = reports.filter((r) => (!type || type === r.kind) && r.search.includes(query));
  const first = page * pagesize;
  const reset = () => {
    setTerm("");
    setType("");
    setPage(0);
  };
  function move(step) {
    setPage(page + step);
    document.getElementById("list").focus();
  }
  return (
    <>
      <header>
        <div className="wrap flex items-center justify-between">
          <a className="brand" href="#findings" onClick={reset}>
            <Scale size={29} strokeWidth={1.7} />
            UK Law Scan
          </a>
          <nav className="flex items-center gap-6 sm:gap-9">
            <a href="#findings" aria-current={!method ? "page" : undefined}>
              Findings
            </a>
            <a href="#methodology" aria-current={method ? "page" : undefined}>
              Methodology
            </a>
          </nav>
        </div>
      </header>
      <main className="wrap">
        <div className="hero flex items-end justify-between">
          <div>
            <p className="snapshot flex items-center gap-2">
              <CalendarDays size={15} />
              Snapshot from {date(data.date)}
            </p>
            <h1>UK legislation scan</h1>
            <p className="intro">
              Automated checks for potential inconsistencies in UK legislation. Each finding needs
              review against the original text.
            </p>
          </div>
          <Parliament />
        </div>
        <dl className="metrics grid grid-cols-2 md:grid-cols-4">
          {[
            [data.records.legislation, "Legislation records"],
            [data.records.legislation_section, "Sections scanned"],
            [data.records.amendment, "Amendment records"],
            [data.queries, "Stone queries"],
          ].map(([n, label]) => (
            <div key={label} className="flex flex-col-reverse">
              <dt>{label}</dt>
              <dd>{format(n)}</dd>
            </div>
          ))}
        </dl>
        {method ? (
          <Method />
        ) : (
          <section id="list" tabIndex={-1}>
            <div className="flex items-center justify-between">
              <h2>
                Findings <span aria-live="polite">{format(items.length)}</span>
              </h2>
              <button className="download" disabled={!items.length} onClick={() => download(items)}>
                <Download size={16} />
                Download CSV
              </button>
            </div>
            <div className="tools flex flex-col gap-3 sm:flex-row">
              <label className="grow">
                <Search size={18} />
                <input
                  aria-label="Search findings"
                  type="search"
                  placeholder="Search by legislation, citation or keyword"
                  value={term}
                  onChange={(e) => {
                    setTerm(e.target.value);
                    setPage(0);
                  }}
                />
              </label>
              <label>
                <SlidersHorizontal size={16} />
                <select
                  aria-label="Finding type"
                  value={type}
                  onChange={(e) => {
                    setType(e.target.value);
                    setPage(0);
                  }}
                >
                  <option value="">All finding types</option>
                  {Object.entries(categories).map(([key, [label]]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
                <ChevronDown size={16} />
              </label>
            </div>
            <div className="columns headings" aria-hidden="true">
              <span>Legislation</span>
              <span>Finding type</span>
              <span>Evidence</span>
            </div>
            <ul>
              {items.slice(first, first + pagesize).map((row) => (
                <Finding key={row.id} row={row} />
              ))}
            </ul>
            {!items.length ? (
              <div className="py-12 text-center">
                <p>No findings match this selection.</p>
                <button className="mt-4 underline" onClick={reset}>
                  Clear filters
                </button>
              </div>
            ) : (
              <div className="pagination flex items-center justify-between">
                <span>
                  {format(first + 1)}–{format(Math.min(first + pagesize, items.length))} of{" "}
                  {format(items.length)}
                </span>
                <div className="flex gap-2">
                  <button disabled={!page} onClick={() => move(-1)}>
                    <ChevronLeft size={16} />
                    Previous
                  </button>
                  <button disabled={first + pagesize >= items.length} onClick={() => move(1)}>
                    Next
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>
            )}
          </section>
        )}
      </main>
      <footer className="wrap">
        Contains public sector information from{" "}
        <a href="https://www.legislation.gov.uk/">legislation.gov.uk</a> via Lex, licensed under the{" "}
        <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">
          Open Government Licence v3.0
        </a>
        .
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
