import { useEffect, useRef, useState } from "react";
import Correction from "./Correction";
import About from "./About";
import { api, type Models } from "./api/client";
type Statement = Models["StatementResponse"];
type Tx = Models["TransactionItemResponse"];
type Issue = Models["ValidationIssueResponse"];
type Metric = Models["CashFlowMetricResponse"];
const friendlyNames: Record<string, string> = {
  reconciled: "Balances match",
  mismatch_detected: "Balance differences found",
  unavailable: "Needs more information",
  earned_income_candidate: "Possible earned income",
  existing_debt_repayment_candidate: "Possible loan repayment",
  rent_housing_candidate: "Possible rent payment",
  utilities_candidate: "Possible utility payment",
  refund_reversal_candidate: "Possible refund or reversal",
  internal_self_transfer_candidate: "Possible own-account transfer",
  loan_proceeds_candidate: "Possible loan credit",
  unknown_review_needed: "Needs review",
  everyday_spending_candidate: "Possible everyday spending",
  atm_cash_withdrawal: "Cash withdrawal",
  cheque_nach_return: "Return-related entry",
  betting_gambling_candidate: "Betting or gaming clue",
  business_supplier_candidate: "Possible supplier payment",
  investment_savings_transfer_candidate: "Possible savings or investment",

  recurring_monthly_income: "Estimated recurring income",
  recurring_mandatory_obligations: "Estimated recurring commitments",
  recurring_debt_monthly: "Recurring loan payments",
  foir_percent: "Income used for loan payments (FOIR)",
  estimated_monthly_surplus: "Estimated monthly surplus",
  cash_withdrawal_ratio_percent: "Cash withdrawal share",
  average_daily_debit_burn: "Average daily money out",
  recurring_income_variability_percent: "Recurring income variation",
  end_of_day_balance_min: "Lowest daily closing balance",
  end_of_day_balance_average: "Average daily closing balance",
  end_of_day_balance_max: "Highest daily closing balance",
  usable_debits_total: "Total money out",
  cash_withdrawals_total: "Total cash withdrawals",
  return_count_last_90_days: "Return-related entries: last 90 days",
  return_count_full_observed_period: "Return-related entries: full period",
  low_balance_days: "Days below your balance threshold",
  longest_low_balance_run: "Longest stretch below your threshold",
  short_term_loan_app_outflows: "Short-term loan-app payment clues",
  irregular_earned_income_total: "Other possible earned income",
  betting_gambling_candidate_debits: "Betting or gaming payment clues",
};
const label = (s: string) =>
  friendlyNames[s] ||
  s
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
const money = (s: string | null | undefined) =>
  s == null ? "Unavailable" : "₹ " + s.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
export default function App() {
  const [page, setPage] = useState(
    window.location.pathname === "/about" ? "about" : "workspace",
  );
  function navigate(next: string) {
    window.history.pushState({}, "", next === "about" ? "/about" : "/");
    setPage(next);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    const sync = () =>
      setPage(window.location.pathname === "/about" ? "about" : "workspace");
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  useEffect(() => {
    document.title =
      page === "about"
        ? "About us | Ledger Review"
        : "Your workspace | Ledger Review";
    document.getElementById(page === "about" ? "about-main" : "main")?.focus();
  }, [page]);

  const [statements, setStatements] = useState<Statement[]>([]),
    [listOffset, setListOffset] = useState(0),
    [listTotal, setListTotal] = useState(0);
  const [selected, setSelected] = useState(""),
    [statement, setStatement] = useState<Statement | null>(null);
  const [analysis, setAnalysis] = useState<
      Models["CashFlowAnalysisResponse"] | null
    >(null),
    [summary, setSummary] = useState<Models["MonthlySummaryResponse"] | null>(
      null,
    );
  const [txs, setTxs] = useState<Tx[]>([]),
    [txTotal, setTxTotal] = useState(0),
    [offset, setOffset] = useState(0),
    [direction, setDirection] = useState(""),
    [query, setQuery] = useState("");
  const [issues, setIssues] = useState<Issue[]>([]),
    [issueTotal, setIssueTotal] = useState(0),
    [issueOffset, setIssueOffset] = useState(0),
    [severity, setSeverity] = useState("");
  const [tab, setTab] = useState("Overview"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [refresh, setRefresh] = useState(0);
  const [evidence, setEvidence] = useState<Tx[] | null>(null),
    [evidenceTitle, setEvidenceTitle] = useState(""),
    [source, setSource] = useState<Models["SourceRowResponse"] | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const focusAfterCorrection = useRef(false);
  const evidenceRequest = useRef(0);
  const evidenceTrigger = useRef<HTMLElement | null>(null);
  const [txError, setTxError] = useState("");
  const [txLoading, setTxLoading] = useState(false),
    [issuesLoading, setIssuesLoading] = useState(false);
  const epoch = useRef(0),
    fileRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    let active = true;
    setListLoading(true);
    api<Models["StatementListResponse"]>(
      `/statements?limit=20&offset=${listOffset}`,
    )
      .then((d) => {
        if (active) {
          setStatements(d.items);
          setListTotal(d.total);
        }
      })
      .catch((e) => active && setError(e.message))
      .finally(() => active && setListLoading(false));
    return () => {
      active = false;
    };
  }, [refresh, listOffset]);
  useEffect(() => {
    if (!selected) {
      epoch.current++; evidenceRequest.current++;
      setStatement(null); setAnalysis(null); setSummary(null); setEvidence(null); setSource(null);
      setBusy(false); setTxLoading(false); setIssuesLoading(false); setTxs([]); setIssues([]);
      setTxTotal(0); setIssueTotal(0); setNotice(''); setTxError('');
      return;
    }
    let active = true;
    epoch.current++;
    setBusy(true);
    setError("");
    setStatement(null);
    setAnalysis(null);
    setSummary(null);
    setEvidence(null);
    setSource(null);
    Promise.all([
      api<Statement>(`/statements/${selected}`),
      api<Models["CashFlowAnalysisResponse"]>(
        `/statements/${selected}/cash-flow-analysis`,
      ),
      api<Models["MonthlySummaryResponse"]>(
        `/statements/${selected}/monthly-summary`,
      ),
    ])
      .then(([s, a, m]) => {
        if (active) {
          setStatement(s);
          setAnalysis(a);
          setSummary(m);
        }
      })
      .catch((e) => active && setError(e.message))
      .finally(() => active && setBusy(false));
    return () => {
      active = false;
    };
  }, [selected, refresh]);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    setTxLoading(true);
    setTxError("");
    setTxs([]);
    api<Models["TransactionListResponse"]>(
      `/statements/${selected}/transactions?limit=50&offset=${offset}${direction ? "&direction=" + direction : ""}`,
    )
      .then((d) => {
        if (active) {
          setTxs(d.items);
          setTxTotal(d.total);
        }
      })
      .catch((e) => active && setTxError(e.message))
      .finally(() => active && setTxLoading(false));
    return () => {
      active = false;
    };
  }, [selected, offset, direction, refresh]);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    setIssuesLoading(true);
    setIssues([]);
    api<Models["IssueListResponse"]>(
      `/statements/${selected}/issues?limit=50&offset=${issueOffset}${severity ? "&severity=" + severity : ""}`,
    )
      .then((d) => {
        if (active) {
          setIssues(d.items);
          setIssueTotal(d.total);
        }
      })
      .catch((e) => active && setError(e.message))
      .finally(() => active && setIssuesLoading(false));
    return () => {
      active = false;
    };
  }, [selected, issueOffset, severity, refresh]);
  async function upload(file: File) {
    setBusy(true);
    setError("");
    const form = new FormData();
    form.append("file", file, file.name);
    form.append("mapping_id", "synthetic_in_standard");
    form.append("mapping_version", "1.0.0");
    try {
      const s = await api<Statement>("/statements", {
        method: "POST",
        body: form,
      });
      setSelected(s.statement_id);
      setOffset(0);
      setIssueOffset(0);
      setRefresh((n) => n + 1);
      setTab("Overview");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }
  async function showEvidence(ids: string[], title: string) {
    if (!document.activeElement?.closest(".evidence"))
      evidenceTrigger.current = document.activeElement as HTMLElement;
    const request = ++evidenceRequest.current;
    const requestEpoch = epoch.current;
    setEvidenceTitle(title);
    setEvidence(null);
    setSource(null);
    setBusy(true);
    setError("");
    try {
      const wanted = new Set(ids),
        found: Tx[] = [];
      for (let page = 0; wanted.size && page < 50000; page += 500) {
        const d = await api<Models["TransactionListResponse"]>(
          `/statements/${selected}/transactions?limit=500&offset=${page}`,
        );
        if (
          requestEpoch !== epoch.current ||
          request !== evidenceRequest.current
        )
          return;
        for (const tx of d.items) {
          if (wanted.delete(tx.transaction_id)) found.push(tx);
        }
        if (page + 500 >= d.total) break;
      }
      if (wanted.size)
        throw new Error(
          "Some evidence rows could not be retrieved. Refresh the statement.",
        );
      setEvidence(found);
    } catch (e) {
      if (requestEpoch === epoch.current && request === evidenceRequest.current)
        setError((e as Error).message);
    } finally {
      if (requestEpoch === epoch.current && request === evidenceRequest.current)
        setBusy(false);
    }
  }
  async function showSource(row: number) {
    if (!document.activeElement?.closest(".evidence"))
      evidenceTrigger.current = document.activeElement as HTMLElement;
    const request = ++evidenceRequest.current;
    setBusy(false);
    const requestEpoch = epoch.current;
    try {
      const data = await api<Models["SourceRowResponse"]>(
        `/statements/${selected}/source-rows/${row}`,
      );
      if (requestEpoch !== epoch.current || request !== evidenceRequest.current)
        return;
      setSource(data);
      setEvidence(null);
    } catch (e) {
      if (requestEpoch === epoch.current && request === evidenceRequest.current)
        setError((e as Error).message);
    }
  }
  useEffect(() => {
    if (focusAfterCorrection.current && statement && !busy && !txLoading) {
      document.getElementById("main")?.focus();
      focusAfterCorrection.current = false;
    }
  }, [statement, busy, txLoading]);
  function choose(s: Statement) {
    setNotice("");
    setSelected(s.statement_id);
    setOffset(0);
    setIssueOffset(0);
    setQuery("");
    setDirection("");
    setSeverity("");
    setTab("Overview");
  }
  useEffect(() => {
    if (evidence !== null || source !== null) {
      const panel = document.querySelector<HTMLElement>(".evidence");
      panel?.scrollIntoView({ block: "start" });
      panel?.focus();
    }
  }, [evidence, source]);
  const matching = txs.filter(
    (t) =>
      (t.raw_narration ?? "").toLowerCase().includes(query.toLowerCase()) ||
      t.source_row_number.toString() === query,
  );
  function ledger(rows: Tx[]) {
    return (
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Source / date</th>
              <th>Narration & interpretation</th>
              <th>Direction</th>
              <th className="num">Amount</th>
              <th className="num">Balance</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.transaction_id}>
                <td>
                  <button
                    className="text-button"
                    onClick={() => showSource(t.source_row_number)}
                  >
                    Row {t.source_row_number}
                  </button>
                  <small>{t.transaction_date}</small>
                </td>
                <td className="narration">
                  <span>{t.raw_narration || "Empty narration"}</span>
                  <small>
                    {label(t.category || "not classified")} ·{" "}
                    {label(t.payment_rail || "unknown")} ·{" "}
                    {t.confidence || "unknown"}
                  </small>
                  <details>
                    <summary>Interpretation details</summary>
                    <Correction
                      transaction={t}
                      onSaved={() => {
                        setNotice(
                          "Category correction saved. The classification history and indicators have been updated.",
                        );
                        focusAfterCorrection.current = true;
                        setRefresh((n) => n + 1);
                      }}
                    />
                    <p>
                      {t.classification_reason ||
                        "Imported before narration rules were available."}
                    </p>
                    <p>{t.classification_caveat}</p>
                    <small>{t.classification_rule_version}</small>
                    <p>Normalized: {t.normalized_narration || "Unavailable"}</p>
                    <button
                      className="text-button"
                      onClick={() => {
                        setTab("Issues");
                        setSeverity("");
                        setIssueOffset(0);
                      }}
                    >
                      Review validation issues
                    </button>
                  </details>
                </td>
                <td>{label(t.direction)}</td>
                <td className="num">{money(t.amount)}</td>
                <td className="num">
                  {t.balance == null ? "—" : money(t.balance)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && (
          <p className="empty-inline">No rows match this view.</p>
        )}
      </div>
    );
  }
  function metricRow(m: Metric) {
    return (
      <details className="metric" key={m.metric_id}>
        <summary>
          <span>{label(m.metric_id)}</span>
          <strong>
            {m.status === "available"
              ? `${m.unit.startsWith("INR") ? money(m.value) : m.value} ${m.unit.startsWith("INR") ? m.unit.replace("INR", "") : m.unit}`
              : "Not enough information"}
          </strong>
        </summary>
        <div className="metric-detail">
          <p>{m.unavailable_reason || m.formula}</p>
          <small>
            {m.coverage_start} to {m.coverage_end} · {m.usable_row_count} usable
            / {m.excluded_row_count} excluded · {m.metric_version}
          </small>
          <ul>
            {m.caveats.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
          <button
            onClick={() =>
              showEvidence(m.evidence_transaction_ids, label(m.metric_id))
            }
          >
            Inspect {m.evidence_transaction_ids.length} evidence rows
          </button>
          <small>{m.issue_ids.length} linked quality issues</small>
        </div>
      </details>
    );
  }
  const headlineMetrics = [
    "recurring_monthly_income",
    "recurring_debt_monthly",
    "estimated_monthly_surplus",
    "foir_percent",
  ];
  return (
    <>
      <a
        className="skip-link"
        href={page === "about" ? "#about-main" : "#main"}
      >
        Skip to content
      </a>
      <header className="topbar">
        <a
          className="brand"
          href="/"
          onClick={(e) => {
            e.preventDefault();
            navigate("workspace");
          }}
        >
          <svg aria-hidden="true" viewBox="0 0 32 32" width="32" height="32">
            <rect
              x="2"
              y="2"
              width="28"
              height="28"
              rx="9"
              fill="currentColor"
            />
            <path
              d="M10 10v12h12M15 17l4-5 4 3"
              fill="none"
              stroke="white"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          Ledger Review
        </a>
        <nav aria-label="Main navigation">
          <a
            href="/"
            aria-current={page === "workspace" ? "page" : undefined}
            onClick={(e) => {
              e.preventDefault();
              navigate("workspace");
            }}
          >
            Workspace
          </a>
          <a
            href="/about"
            aria-current={page === "about" ? "page" : undefined}
            onClick={(e) => {
              e.preventDefault();
              navigate("about");
            }}
          >
            About us
          </a>
        </nav>
        <span className="environment">Practice mode</span>
      </header>
      <div className="practice-banner">
        Explore cash flow with practice statements. Use fictional data only.{" "}
        <a href="/synthetic_six_months.csv" download>
          Get practice data
        </a>
      </div>
      {page === "about" && (
        <About openWorkspace={() => navigate("workspace")} />
      )}
      <div className="shell" hidden={page !== "workspace"}>
        <aside>
          <div className="rail-heading">Your workspace</div>
          <div className="rail-shortcuts">
            <button
              onClick={() => {
                setSelected("");
                navigate("workspace");
              }}
            >
              Dashboard
            </button>
            <button onClick={() => navigate("about")}>How it works</button>
          </div>
          <div className="aside-title">
            <h2>Statements</h2>
            <button
              className="text-button"
              onClick={() => setRefresh((n) => n + 1)}
            >
              Refresh
            </button>
          </div>
          <button
            className="primary upload"
            disabled={busy}
            onClick={() => fileRef.current?.click()}
          >
            Upload statement
          </button>
          <input
            aria-label="Upload synthetic CSV"
            ref={fileRef}
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void upload(f);
            }}
          />
          <p className="hint">
            CSV files · Dates: YYYY-MM-DD · INR
            <br />
            Up to 10 MiB · Practice data only
          </p>
          {listLoading && <p role="status">Loading saved statements...</p>}
          <nav aria-label="Statements">
            {statements.map((s) => (
              <button
                key={s.statement_id}
                aria-current={selected === s.statement_id ? "page" : undefined}
                className={
                  "statement " + (selected === s.statement_id ? "selected" : "")
                }
                onClick={() => choose(s)}
              >
                <strong>{s.source_filename || "Untitled statement"}</strong>
                <span>
                  {s.observed_start || "No usable dates"} —{" "}
                  {s.observed_end || "—"}
                </span>
                <small>
                  {s.raw_row_count} rows · {s.issue_counts.total} issues
                </small>
              </button>
            ))}
          </nav>
          {!listLoading && !error && !statements.length && (
            <p className="hint">
              No imports yet. Import a synthetic CSV to begin.
            </p>
          )}
          <div className="pager">
            <button
              disabled={!listOffset}
              onClick={() => setListOffset((n) => Math.max(0, n - 20))}
            >
              Previous
            </button>
            <button
              disabled={listOffset + 20 >= listTotal}
              onClick={() => setListOffset((n) => n + 20)}
            >
              Next
            </button>
          </div>
          <p className="hint">{listTotal} saved imports</p>
        </aside>
        <main id="main" tabIndex={-1}>
          {notice && <p role="status">{notice}</p>}
          <div className="workspace-head">
            <div>
              <h1>
                {statement?.source_filename || "Your cash-flow workspace"}
              </h1>
              <p>
                {statement
                  ? `${statement.observed_start || "Unknown period"} to ${statement.observed_end || "unknown"} · ${statement.raw_row_count} source rows`
                  : "See your money in, money out, and the story behind the numbers."}
              </p>
            </div>
            {statement && (
              <span
                className={
                  "status " +
                  (statement.reconciliation_status === "reconciled"
                    ? "good"
                    : "review")
                }
              >
                {label(statement.reconciliation_status)}
              </span>
            )}
          </div>
          {error && (
            <div role="alert" className="alert">
              <strong>Unable to complete request</strong>
              <p>{error}</p>
              <button
                onClick={() => {
                  setError("");
                  setRefresh((n) => n + 1);
                }}
              >
                Refresh statement data
              </button>
              <small>
                For an upload or evidence failure, repeat the original action
                after checking the message.
              </small>
            </div>
          )}
          {busy && (
            <p role="status" className="loading">
              Loading statement data…
            </p>
          )}
          {!selected ? (
            <section className="welcome">
              <div className="welcome-copy">
                <h2>See the bigger financial picture.</h2>
                <p>
                  Bring your transactions into one clear view. Understand
                  monthly cash flow, spot recurring payments, and see what
                  deserves a closer look.
                </p>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => fileRef.current?.click()}
                >
                  Upload your practice CSV
                </button>
                <button
                  className="sample-action"
                  disabled={busy}
                  onClick={async () => {
                    try {
                      const response = await fetch("/synthetic_six_months.csv");
                      if (!response.ok)
                        throw new Error("Practice file could not be loaded.");
                      await upload(
                        new File(
                          [await response.blob()],
                          "synthetic_six_months.csv",
                          { type: "text/csv" },
                        ),
                      );
                    } catch (e) {
                      setError((e as Error).message);
                    }
                  }}
                >
                  Explore sample analysis
                </button>
                <a
                  className="welcome-help"
                  href="/about"
                  onClick={(e) => {
                    e.preventDefault();
                    navigate("about");
                  }}
                >
                  New here? See how it works
                </a>
              </div>
              <div className="practice-start">
                <h3>Try it with six months of activity</h3>
                <p>
                  A fictional salary, EMIs, rent, utility bills, and cash
                  withdrawals—all ready to explore.
                </p>
                <a
                  className="download-link"
                  href="/synthetic_six_months.csv"
                  download
                >
                  Download practice statement
                </a>
                <small>
                  Download the file, then upload it here. No personal details
                  needed.
                </small>
              </div>
              <ol className="journey">
                <li>
                  <strong>Upload</strong>
                  <span>Choose a supported practice CSV.</span>
                </li>
                <li>
                  <strong>Understand</strong>
                  <span>Review totals and recurring patterns.</span>
                </li>
                <li>
                  <strong>Look closer</strong>
                  <span>Inspect the evidence behind any result.</span>
                </li>
              </ol>
            </section>
          ) : (
            statement && (
              <>
                <nav className="tabs" aria-label="Review views">
                  {["Overview", "Transactions", "Issues", "Indicators"].map(
                    (t) => (
                      <button
                        aria-current={tab === t ? "page" : undefined}
                        key={t}
                        onClick={() => setTab(t)}
                      >
                        {t}
                        {t === "Issues"
                          ? ` (${statement.issue_counts.total})`
                          : ""}
                      </button>
                    ),
                  )}
                </nav>
                {tab === "Overview" && (
                  <>
                    <dl className="balance-strip">
                      {headlineMetrics.map((id) => {
                        const metric = analysis?.metrics.find(
                          (m) => m.metric_id === id,
                        );
                        return (
                          <div key={id}>
                            <dt>{label(id)}</dt>
                            <dd>
                              {metric?.value == null
                                ? "Not enough information"
                                : metric.unit === "percent"
                                  ? metric.value + "%"
                                  : money(metric.value)}
                            </dd>
                            <small>
                              {metric?.unit === "percent"
                                ? "Debt payments / recurring income"
                                : "Monthly estimate · candidate flows"}
                            </small>
                          </div>
                        );
                      })}
                    </dl>
                    <section className="cash-chart">
                      <div className="chart-title">
                        <div>
                          <h2>Cash flow over time</h2>
                          <p>Monthly money in and out, from your statement.</p>
                        </div>
                        <div className="chart-legend">
                          <span>Money in</span>
                          <span>Money out</span>
                        </div>
                      </div>
                      <div
                        className="chart-plot"
                        aria-label="Monthly cash flow chart"
                      >
                        {summary?.months.map((m) => (
                          <button
                            className="chart-month"
                            key={m.month}
                            onClick={() =>
                              showEvidence(
                                m.evidence_transaction_ids,
                                m.month + " cash flow",
                              )
                            }
                            aria-label={
                              m.month +
                              " money in " +
                              m.total_credits +
                              " money out " +
                              m.total_debits
                            }
                          >
                            <span className="chart-bars">
                              <span
                                className="bar-in"
                                style={{ height: m.chart_credit_percent + "%" }}
                              />
                              <span
                                className="bar-out"
                                style={{ height: m.chart_debit_percent + "%" }}
                              />
                            </span>
                            <span>{m.month}</span>
                          </button>
                        ))}
                      </div>
                      <small>
                        Common scale across months. Click a month to inspect its
                        evidence. Gross totals include transfers.
                      </small>
                    </section>

                    <div className="notice">
                      <strong>
                        Check your statement before using the estimates
                      </strong>
                      <p>
                        {statement.invalid_row_count} invalid rows retained ·{" "}
                        {statement.issue_counts.warning} warnings ·{" "}
                        {statement.issue_counts.error} errors. Categories are
                        candidates for review; unavailable values need more
                        evidence.
                      </p>
                    </div>
                    <section>
                      <h2>Monthly ledger</h2>
                      <p className="hint">
                        Gross credits and debits. Self-transfers remain
                        included.
                      </p>
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Month</th>
                              <th className="num">Money in</th>
                              <th className="num">Money out</th>
                              <th className="num">Net cash flow</th>
                              <th>Evidence</th>
                            </tr>
                          </thead>
                          <tbody>
                            {summary?.months.map((m) => (
                              <tr key={m.month}>
                                <td>{m.month}</td>
                                <td className="num">
                                  {money(m.total_credits)}
                                </td>
                                <td className="num">{money(m.total_debits)}</td>
                                <td className="num">
                                  {money(m.net_cash_flow)}
                                </td>
                                <td>
                                  <button
                                    onClick={() =>
                                      showEvidence(
                                        m.evidence_transaction_ids,
                                        m.month + " ledger",
                                      )
                                    }
                                  >
                                    {m.usable_row_count} rows
                                  </button>
                                  <small>{m.excluded_row_count} excluded</small>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {!summary?.months.length && (
                        <p>No usable monthly ledger is available.</p>
                      )}
                    </section>
                    <section>
                      <h2>Possible recurring income & payments</h2>
                      <p className="hint">{analysis?.recurrence_rule}</p>
                      {analysis?.recurring_flows.length ? (
                        <div className="table-scroll">
                          <table>
                            <thead>
                              <tr>
                                <th>Counterparty clue</th>
                                <th>Category</th>
                                <th>Months</th>
                                <th className="num">Monthly estimate</th>
                                <th>Evidence</th>
                              </tr>
                            </thead>
                            <tbody>
                              {analysis.recurring_flows.map((f, i) => (
                                <tr key={i}>
                                  <td>{f.counterparty}</td>
                                  <td>{label(f.category)}</td>
                                  <td>{f.observed_months}</td>
                                  <td className="num">
                                    {money(f.estimated_monthly_amount)}
                                  </td>
                                  <td>
                                    <button
                                      onClick={() =>
                                        showEvidence(
                                          f.evidence_transaction_ids,
                                          f.counterparty,
                                        )
                                      }
                                    >
                                      Inspect rows
                                    </button>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : (
                        <p className="empty-inline">
                          No consistent recurring pattern was found. Try a
                          statement covering at least three consecutive months.
                        </p>
                      )}
                    </section>
                    <section>
                      <h2>Income by month</h2>
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Month</th>
                              <th>Recurring candidate</th>
                              <th>Irregular candidate</th>
                            </tr>
                          </thead>
                          <tbody>
                            {analysis?.income_by_month.map((m) => (
                              <tr key={m.month}>
                                <td>{m.month}</td>
                                <td>
                                  <button
                                    onClick={() =>
                                      showEvidence(
                                        m.recurring_evidence_transaction_ids,
                                        m.month + " recurring income",
                                      )
                                    }
                                  >
                                    {money(m.recurring_income)}
                                  </button>
                                </td>
                                <td>
                                  <button
                                    onClick={() =>
                                      showEvidence(
                                        m.irregular_evidence_transaction_ids,
                                        m.month + " irregular income",
                                      )
                                    }
                                  >
                                    {money(m.irregular_income)}
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  </>
                )}
                {tab === "Transactions" && (
                  <section>
                    <div className="filters">
                      <label>
                        Search this page
                        <input
                          value={query}
                          placeholder="Narration or source row"
                          onChange={(e) => setQuery(e.target.value)}
                        />
                      </label>
                      <label>
                        Direction
                        <select
                          aria-label="Direction"
                          value={direction}
                          onChange={(e) => {
                            setDirection(e.target.value);
                            setOffset(0);
                          }}
                        >
                          <option value="">All directions</option>
                          <option value="credit">Credit</option>
                          <option value="debit">Debit</option>
                          <option value="unknown">Unknown</option>
                        </select>
                      </label>
                    </div>
                    {txLoading ? (
                      <p role="status">Loading transaction rows...</p>
                    ) : txError ? (
                      <p role="alert">{txError}</p>
                    ) : (
                      ledger(matching)
                    )}
                    <div className="pager">
                      <button
                        disabled={!offset}
                        onClick={() => setOffset((n) => Math.max(0, n - 50))}
                      >
                        Previous 50
                      </button>
                      <span>
                        {txTotal ? offset + 1 : 0}–
                        {Math.min(offset + 50, txTotal)} of {txTotal}
                      </span>
                      <button
                        disabled={offset + 50 >= txTotal}
                        onClick={() => setOffset((n) => n + 50)}
                      >
                        Next 50
                      </button>
                    </div>
                  </section>
                )}
                {tab === "Issues" && (
                  <section>
                    <label>
                      Severity
                      <select
                        aria-label="Severity"
                        value={severity}
                        onChange={(e) => {
                          setSeverity(e.target.value);
                          setIssueOffset(0);
                        }}
                      >
                        <option value="">All severities</option>
                        {["error", "warning", "info"].map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    </label>
                    {issues.map((i) => (
                      <article className="issue" key={i.issue_id}>
                        <div>
                          <span className="status review">{i.severity}</span>{" "}
                          <strong>{label(i.code)}</strong>
                        </div>
                        <p>{i.message}</p>
                        {i.source_row_number != null && (
                          <button
                            onClick={() => showSource(i.source_row_number!)}
                          >
                            Inspect source row {i.source_row_number}
                          </button>
                        )}
                        <details>
                          <summary>Validation evidence</summary>
                          <pre>
                            {JSON.stringify(
                              { expected: i.expected, observed: i.observed },
                              null,
                              2,
                            )}
                          </pre>
                          <small>{i.rule_version}</small>
                        </details>
                      </article>
                    ))}
                    {issuesLoading && <p role="status">Loading issues...</p>}
                    {!issuesLoading && !error && !issues.length && (
                      <p className="empty-inline">
                        No issues match this filter.
                      </p>
                    )}
                    <div className="pager">
                      <button
                        disabled={!issueOffset}
                        onClick={() =>
                          setIssueOffset((n) => Math.max(0, n - 50))
                        }
                      >
                        Previous
                      </button>
                      <span>{issueTotal} issues</span>
                      <button
                        disabled={issueOffset + 50 >= issueTotal}
                        onClick={() => setIssueOffset((n) => n + 50)}
                      >
                        Next
                      </button>
                    </div>
                  </section>
                )}
                {tab === "Indicators" && (
                  <section>
                    <h2>Cash-flow indicators</h2>
                    <p>
                      Open a calculation to review its formula, limitations, and
                      supporting rows.
                    </p>
                    {analysis?.metrics.map(metricRow)}
                  </section>
                )}
              </>
            )
          )}
          {evidence !== null && (
            <section
              className="evidence"
              tabIndex={-1}
              aria-label="Metric evidence"
            >
              <div className="aside-title">
                <h2>{evidenceTitle}</h2>
                <button
                  onClick={() => {
                    setEvidence(null);
                    evidenceTrigger.current?.focus();
                  }}
                >
                  Close evidence
                </button>
              </div>
              {ledger(evidence)}
            </section>
          )}
          {source && (
            <section
              className="evidence"
              tabIndex={-1}
              aria-label="Raw source row"
            >
              <div className="aside-title">
                <h2>
                  Source row {source.row_number} · {source.row_status}
                </h2>
                <button
                  onClick={() => {
                    setSource(null);
                    evidenceTrigger.current?.focus();
                  }}
                >
                  Close source
                </button>
              </div>
              <p>Exact decoded cells, in original column order.</p>
              <dl>
                {source.raw_cells.map((c) => (
                  <div className="cell" key={c.column_index}>
                    <dt>
                      {c.column_index}: {c.header || "Unnamed column"}
                    </dt>
                    <dd>
                      <pre>{c.value ?? "Missing cell"}</pre>
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
          <footer>
            Practice data only · Estimates support human review · No loan
            decision is made
          </footer>
        </main>
      </div>
    </>
  );
}
