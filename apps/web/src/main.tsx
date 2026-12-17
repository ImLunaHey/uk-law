import {
  type ColumnDef,
  type Row,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from "@tanstack/react-table";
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
  ArrowUpDown,
} from "lucide-react";
import "@fontsource/source-serif-4/latin-600.css";
import "./style.css";
import Parliament from "./Parliament";
import data from "./scan.json";
import audit from "./audit.json";

type Kind = keyof typeof data.patterns | "period";
const categories = {
  period: [
    "Reversed dates",
    "The order states a cessation date on or before its start date. Check the published text and any corrections.",
  ],
  commencement: [
    "Early start date",
    "The stated start precedes the recorded making or enactment date. Check the original text, retrospective provisions and metadata.",
  ],
  commencement_year: [
    "Early start year",
    "The stated start precedes the catalogue year. Only the year was available. Check the original text and metadata.",
  ],
  date_range: [
    "Reversed period",
    "The stated period ends before it starts. Check the source wording and any changes to these dates.",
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
    "Unresolved reference",
    "The target number is absent from the available index for this provision type. The dataset may be incomplete.",
  ],
  definitions: [
    "Unresolved definition",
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
} satisfies Record<Kind, [string, string]>;

function isKind(value: string): value is Kind {
  return Object.hasOwn(categories, value);
}

const format = (n: number) => n.toLocaleString("en-GB");
const date = (s: string) =>
  new Date(s).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const sourceUrl = (path: string) =>
  "https://www.legislation.gov.uk/" + path.split("/").map(encodeURIComponent).join("/");
const pagesize = 10;
const reviews: Record<string, string[]> = audit.snapshot === data.date ? audit.reviews : {};
const confirmed = "Confirmed textual discrepancy";
const reports = data.reports.map((fields, id) => {
  const [kind, path, title, quote, detail, stamp] = fields;
  if (fields.length !== 6 || !isKind(kind)) throw new Error(`Invalid scan row ${id}`);
  const [assessment, note, evidenceUrl] = reviews[JSON.stringify([kind, path, quote, detail])] ?? [
    "Unreviewed",
    "",
    "",
  ];
  const citation = path
    .replace(
      /^([a-z]+)\/(\d{4})\/(\d+)/,
      (_, prefix: string, year: string, n: string) => prefix.toUpperCase() + " " + year + "/" + n,
    )
    .replace(/\/(section|schedule|article|regulation)\//, " · $1 ");
  return {
    kind,
    path,
    title,
    quote,
    detail,
    id,
    assessment,
    note,
    evidenceUrl,
    citation,
    documentDate: stamp || undefined,
    search: [path, title, quote, detail, citation, assessment, note, categories[kind][0]]
      .join(" ")
      .toLowerCase(),
  };
});
type Report = (typeof reports)[number];
const viewNames = ["Confirmed", "Unverified", "All flags"] as const;
type View = (typeof viewNames)[number];
const views: Record<View, Report[]> = {
  Confirmed: reports.filter((r) => r.assessment === confirmed),
  Unverified: reports.filter((r) =>
    ["Unresolved", "Likely context issue", "Unreviewed"].includes(r.assessment),
  ),
  "All flags": reports,
};

const descriptions: Record<View, string> = {
  Confirmed:
    "We checked these discrepancies against the published text. They may have been corrected since publication.",
  Unverified: "These candidates still need review. Some may refer to a different law.",
  "All flags":
    "Every automated flag, including explained cases and duplicates. Expand a row for the review notes.",
};

function download(rows: Report[], view: View) {
  const escape = (value: string) =>
    '"' + (/^[=+@-]/.test(value) ? "'" : "") + value.replaceAll('"', '""') + '"';
  const csv = [
    [
      "Pattern",
      "Legislation",
      "Citation",
      "Document date",
      "Evidence",
      "Detail",
      "Source",
      "Assessment",
      "Review note",
      "Review link",
    ],
    ...rows.map((r) => [
      categories[r.kind][0],
      r.title,
      r.citation,
      r.documentDate ?? "",
      r.quote,
      r.detail,
      sourceUrl(r.path),
      r.assessment,
      r.note,
      r.evidenceUrl,
    ]),
  ]
    .map((row) => row.map(escape).join(","))
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
  a.download = "uk-law-scan-" + view.toLowerCase().replace(" ", "-") + "-" + data.date + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function documentDate(stamp?: string) {
  if (!stamp) return "Date unknown";
  return stamp.length === 4 ? stamp : date(stamp);
}

const columns: ColumnDef<Report>[] = [
  { accessorKey: "documentDate", sortingFn: "basic", sortUndefined: "last" },
  {
    accessorKey: "title",
    header: "Legislation",
    cell: ({ row }) => (
      <span className="min-w-0">
        <span className={row.getIsExpanded() ? "block" : "line-clamp-2"}>{row.original.title}</span>
        <span className="citation">
          {row.original.citation} · {documentDate(row.original.documentDate)}
        </span>
      </span>
    ),
  },
  {
    accessorKey: "kind",
    header: "Finding type",
    filterFn: "equalsString",
    cell: ({ row }) => (
      <span className={"tag " + row.original.kind}>{categories[row.original.kind][0]}</span>
    ),
  },
  {
    accessorKey: "quote",
    header: "Evidence",
    cell: ({ row }) => {
      const { kind, detail, quote, assessment, note } = row.original;
      const [start, end] = detail.split(" / ");
      return (
        <span className="evidence">
          {kind === "period" ? (
            <>
              Starts {date(start)} <br />
              Ends {date(end)}
            </>
          ) : assessment === confirmed ? (
            note
          ) : (
            quote
          )}
        </span>
      );
    },
  },
  { accessorKey: "search", filterFn: "includesString" },
];

function Finding({ row }: { row: Row<Report> }) {
  const { kind, path, quote, detail, assessment, note, evidenceUrl } = row.original;
  const description = categories[kind][1];
  const target =
    kind === "refs" || kind === "definitions"
      ? detail.match(/^https?:\/\/www\.legislation\.gov\.uk\/id\/(.+) target absent$/)?.[1]
      : undefined;
  const open = row.getIsExpanded();
  const period = kind === "period";
  const numeric = [
    "age_bounds",
    "age_overlap",
    "deadline",
    "commencement",
    "commencement_year",
    "date_range",
  ].includes(kind);
  return (
    <li>
      <button
        className="entry columns"
        onClick={row.getToggleExpandedHandler()}
        aria-expanded={open}
      >
        {row.getVisibleCells().map((cell) => (
          <React.Fragment key={cell.id}>
            {flexRender(cell.column.columnDef.cell, cell.getContext())}
          </React.Fragment>
        ))}
        <ChevronDown className={open ? "rotate-180" : ""} size={18} />
      </button>
      {open && (
        <div className="detail">
          <p>
            <strong>{assessment}</strong> ·{" "}
            {assessment === confirmed && !period ? quote : note || description}
          </p>
          {evidenceUrl && evidenceUrl !== sourceUrl(path) && (
            <p>
              <a href={evidenceUrl} target="_blank" rel="noreferrer">
                {assessment === confirmed ? "View published PDF" : "Review source"}{" "}
                <ArrowUpRight size={16} />
              </a>
            </p>
          )}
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
          ) : target ? (
            <p className="break-all">
              <a href={sourceUrl(target)} target="_blank" rel="noreferrer">
                Check cited provision · {target}
              </a>
            </p>
          ) : (
            !numeric && !period && <p className="break-all">{detail}</p>
          )}
          <a href={sourceUrl(path)} target="_blank" rel="noreferrer">
            {target ? "View source passage" : "View on legislation.gov.uk"}{" "}
            <ArrowUpRight size={16} />
          </a>
        </div>
      )}
    </li>
  );
}
const coverage = data.coverage;
const percent = (count: number, total: number) =>
  total ? ((100 * count) / total).toFixed(1) + "%" : "—";

function Coverage() {
  return (
    <div className="coverage">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <strong>Stone coverage · {percent(coverage.checked, coverage.linked)}</strong>
        <span>
          {format(coverage.checked)} of {format(coverage.linked)} documents with text
        </span>
      </div>
      <progress
        aria-label="Documents with at least one Stone check"
        value={coverage.checked}
        max={coverage.linked}
      />
      <p>
        Each document counts once if Stone checked at least one clause.{" "}
        <a href="#methodology">How we count</a>
      </p>
    </div>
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
        Of {format(data.coverage.catalog)} distinct document IDs, {format(data.coverage.linked)} had
        linked text. Stone checked specific clauses from {format(data.coverage.checked)} of those
        documents ({percent(coverage.checked, coverage.linked)}). That leaves{" "}
        {format(coverage.linked - coverage.checked)} documents with text and no Stone check. Another{" "}
        {format(coverage.catalog - coverage.linked)} catalogue records lack linked text.
      </p>
      <p>
        Commencement checks compare an instrument’s own start with its recorded making or enactment
        date. We skip clauses that appear to quote another law, insert replacement text or have
        unclear authorship. Annexes and schedules need a matching parent citation. When only a year
        is available, Stone can detect an earlier year but cannot check the order of dates within
        that year. Excluding documents with only this year check leaves{" "}
        {format(data.coverage.beyondYear)} documents. Coverage counts documents with at least one
        checked clause. No whole-document proof is implied.
      </p>
      <p>
        To reach every document we need the missing texts and more rules for the remaining wording.
        Checking every clause would also require mapping definitions, exceptions, amendments and
        cross-references across documents and reviewing each translation.
      </p>
      <p>
        Document dates use the enactment or making date recorded by Lex. If only the year is
        available, the year is shown. Undated records appear last in both date orders.
      </p>
      <p>
        <a href="https://github.com/remorses/stone-lang">Stone</a> checks dates, whole-year age
        ranges and deadlines. We exclude apparent quotations, replacement provisions and embedded
        laws from comparisons within the parent document. Where an amendment clearly names the
        target Act, we check its references against that Act. For competing edits we verify both
        provision links against their recorded instruments. These rules can miss context. Each
        finding needs source review.
      </p>
      <p>
        The table counts all {format(reports.length)} automated flags. Confirmed findings are
        discrepancies checked against published documents, including dates that disagree and
        competing amendments. Unverified includes unresolved cases and possible context errors. All
        flags also includes explained cases, duplicate definitions and earlier starts where the
        heading and provision agree. The review combines automated comparisons with manual source
        checks.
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
            if (!isKind(kind)) throw new Error("Unknown finding type");
            const m = kind === "period" ? { queries: data.orders } : data.patterns[kind];
            return (
              <tr key={kind}>
                <td>{label}</td>
                <td>{format("queries" in m ? m.queries : m.extracted)}</td>
                <td>{format(reports.filter((r) => r.kind === kind).length)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        Counts include individual clauses, pairs and references. Definition lookups can also appear
        as missing references. The list excludes {format(data.patterns.refs.unindexed)} references
        without a usable index or a clear target document. Quoted amendment text can refer to the
        Act being amended. The order check runs several solver queries per order.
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
  const [view, setView] = useState<View>(views.Confirmed.length ? "Confirmed" : "Unverified");
  const [term, setTerm] = useState("");
  const table = useReactTable({
    data: views[view],
    getRowId: (row) => String(row.id),
    columns,
    initialState: {
      columnVisibility: { search: false, documentDate: false },
      pagination: { pageSize: pagesize, pageIndex: 0 },
    },
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getRowCanExpand: () => true,
  });
  const type = table.getColumn("kind");
  const search = table.getColumn("search");
  if (!type || !search) throw new Error("Missing filter column");
  const sort = table.getState().sorting[0];
  const items = table.getSortedRowModel().rows;
  const first = table.getState().pagination.pageIndex * pagesize;
  const reset = () => {
    setTerm("");
    table.resetColumnFilters();
    table.resetSorting();
    table.resetPageIndex();
    table.resetExpanded();
  };
  function move(step: 1 | -1) {
    table.setPageIndex((index) => index + step);
    document.getElementById("list")?.focus();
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
              Explore discrepancies in published UK legislation and review potential issues flagged
              by automated checks.
            </p>
          </div>
          <Parliament />
        </div>
        <dl className="metrics grid grid-cols-2 md:grid-cols-4">
          {(
            [
              [data.records.legislation, "Legislation records"],
              [data.records.legislation_section, "Sections scanned"],
              [data.records.amendment, "Amendment records"],
              [data.queries, "Stone queries"],
            ] as const
          ).map(([n, label]) => (
            <div key={label} className="flex flex-col-reverse">
              <dt>{label}</dt>
              <dd>{format(n)}</dd>
            </div>
          ))}
        </dl>
        <Coverage />
        {method ? (
          <Method />
        ) : (
          <section id="list" tabIndex={-1}>
            <div className="flex items-center justify-between">
              <h2>
                Findings <span aria-live="polite">{format(items.length)}</span>
              </h2>
              <button
                className="download"
                disabled={!items.length}
                onClick={() =>
                  download(
                    items.map((row) => row.original),
                    view,
                  )
                }
              >
                <Download size={16} />
                Download CSV
              </button>
            </div>
            <div className="views" role="group" aria-label="Review status">
              {viewNames.map((name) => (
                <button
                  key={name}
                  aria-pressed={view === name}
                  onClick={() => {
                    if (name !== view) {
                      reset();
                      setView(name);
                    }
                  }}
                >
                  {name} <span>{format(views[name].length)}</span>
                </button>
              ))}
            </div>
            <p className="view-note" aria-live="polite">
              {descriptions[view]}
            </p>
            <div className="tools flex flex-col gap-3 lg:flex-row">
              <label className="grow">
                <Search size={18} />
                <input
                  aria-label="Search findings"
                  type="search"
                  placeholder="Search by legislation, citation or keyword"
                  value={term}
                  onChange={(e) => {
                    setTerm(e.target.value);
                    search.setFilterValue(e.target.value.trim());
                  }}
                />
              </label>
              <label>
                <SlidersHorizontal size={16} />
                <select
                  aria-label="Finding type"
                  value={String(type.getFilterValue() ?? "")}
                  onChange={(e) => {
                    type.setFilterValue(e.target.value);
                  }}
                >
                  <option value="">All finding types</option>
                  {Object.entries(categories)
                    .filter(([key]) => views[view].some((row) => row.kind === key))
                    .map(([key, [label]]) => (
                      <option key={key} value={key}>
                        {label}
                      </option>
                    ))}
                </select>
                <ChevronDown size={16} />
              </label>
              <label>
                <ArrowUpDown size={16} />
                <select
                  aria-label="Sort by document date"
                  value={sort ? (sort.desc ? "desc" : "asc") : ""}
                  onChange={(e) => {
                    const order = e.target.value;
                    table.setSorting(order ? [{ id: "documentDate", desc: order === "desc" }] : []);
                    table.resetPageIndex();
                  }}
                >
                  <option value="">Default order</option>
                  <option value="desc">Newest first</option>
                  <option value="asc">Oldest first</option>
                </select>
                <ChevronDown size={16} />
              </label>
            </div>
            <div className="columns headings" aria-hidden="true">
              {table.getFlatHeaders().map((header) => (
                <span key={header.id}>
                  {flexRender(header.column.columnDef.header, header.getContext())}
                </span>
              ))}
            </div>
            <ul>
              {table.getRowModel().rows.map((row) => (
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
                  <button disabled={!table.getCanPreviousPage()} onClick={() => move(-1)}>
                    <ChevronLeft size={16} />
                    Previous
                  </button>
                  <button disabled={!table.getCanNextPage()} onClick={() => move(1)}>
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
const root = document.getElementById("root");
if (!root) throw new Error("Missing application root");
createRoot(root).render(<App />);
