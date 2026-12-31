export default function About({
  openWorkspace,
}: {
  openWorkspace: () => void;
}) {
  return (
    <main className="about-page" id="about-main" tabIndex={-1}>
      <div className="about-intro">
        <h1>A clearer picture behind every statement.</h1>
        <p>
          Ledger Review helps people turn a long list of bank transactions into
          an understandable cash-flow story—with the evidence always close by.
        </p>
        <button className="primary" onClick={openWorkspace}>
          Explore the workspace
        </button>
      </div>
      <div className="about-layout">
        <nav className="about-index" aria-label="About this project">
          <a href="#our-purpose">Why this project exists</a>
          <a href="#our-approach">How it works</a>
          <a href="#how-to-use">How to use the app</a>
          <a href="#understanding-results">Understanding your results</a>
        </nav>
        <div>
          <section id="our-purpose">
            <h2>More context. Less manual searching.</h2>
            <p>
              A bank statement records what moved in and out of an account.
              Understanding that activity can take much longer: which payments
              repeat, what looks like income, and whether the numbers add up.
            </p>
            <p>
              This is especially relevant when reviewing the cash flow of
              freelancers, gig workers, first-time earners, and small businesses
              whose traditional credit history may be limited. Ledger Review was
              created to make that review easier to follow and easier to
              explain.
            </p>
            <p>
              The goal is practical: organise the statement, highlight patterns
              worth reviewing, and let a person inspect the transactions behind
              each result.
            </p>
          </section>
          <section id="our-approach">
            <h2>From transactions to a useful overview.</h2>
            <div className="approach-row">
              <h3>Organise</h3>
              <p>
                The app reads a supported CSV and presents dates, amounts,
                incoming money, and outgoing payments in a consistent view. The
                original rows remain available.
              </p>
            </div>
            <div className="approach-row">
              <h3>Check</h3>
              <p>
                Missing details, unusual values, repeated-looking rows, and
                balance differences are flagged so you can review the quality of
                the statement first.
              </p>
            </div>
            <div className="approach-row">
              <h3>Understand</h3>
              <p>
                Transaction descriptions offer clues about salary, EMIs, rent,
                utilities, and cash withdrawals. Repeated activity across months
                helps identify possible recurring income and commitments.
              </p>
            </div>
            <div className="approach-row">
              <h3>Explore</h3>
              <p>
                Monthly totals and cash-flow estimates come with explanations
                and supporting transactions. You can inspect a result instead of
                having to trust a number without context.
              </p>
            </div>
          </section>
          <section id="how-to-use">
            <h2>Your first statement, step by step.</h2>
            <p>
              No real statement is needed. Start with the fictional six-month
              example to explore all the main views.
            </p>
            <a
              className="download-link"
              href="/synthetic_six_months.csv"
              download
            >
              Download the six-month practice CSV
            </a>
            <ol className="guide-steps">
              <li>
                <h3>Upload the practice file</h3>
                <p>
                  Open the workspace, choose Upload statement, and select the
                  CSV you downloaded. Your file should use the supported date,
                  amount, direction, and description columns.
                </p>
              </li>
              <li>
                <h3>Start with the overview</h3>
                <p>
                  Choose your statement from the saved list. Compare monthly
                  money in, money out, and net cash flow. Then look at the
                  possible recurring income and payments.
                </p>
              </li>
              <li>
                <h3>Check anything that needs attention</h3>
                <p>
                  Open Issues to review missing details or balance differences.
                  Select a source row to see exactly what the file contained.
                </p>
              </li>
              <li>
                <h3>Follow the evidence</h3>
                <p>
                  Use Transactions to search the current page or filter incoming
                  and outgoing money. In Indicators, expand any result to read
                  the calculation and inspect its supporting rows.
                </p>
              </li>
              <li>
                <h3>Review a category when needed</h3>
                <p>
                  Open a transaction’s interpretation details to change its
                  suggested category with a reason. The change is recorded in
                  history; the original statement amounts and source text stay
                  unchanged.
                </p>
              </li>
            </ol>
            <button className="primary" onClick={openWorkspace}>
              Ready? Open the workspace
            </button>
          </section>
          <section id="understanding-results">
            <h2>Useful estimates, with honest limits.</h2>
            <details open>
              <summary>Why does a result say “Not enough information”?</summary>
              <p>
                Some results need several months of consistent activity or
                complete running balances. When the evidence does not support a
                calculation, the app explains what is missing rather than
                inventing a value.
              </p>
            </details>
            <details>
              <summary>Are suggested categories confirmed facts?</summary>
              <p>
                No. A description mentioning salary or a lender is a clue. It
                does not verify the purpose of a transaction, account ownership,
                employment, or a person’s behaviour.
              </p>
            </details>
            <details>
              <summary>Why can surplus differ from net cash flow?</summary>
              <p>
                Net cash flow compares all usable money in and out. Estimated
                surplus considers recurring income and selected recurring
                commitments. Cash withdrawals and one-off payments can make the
                results different.
              </p>
            </details>
            <details>
              <summary>Does the app make a loan decision?</summary>
              <p>
                No. It supports human review. It does not issue a credit score,
                approve a loan, or guarantee repayment.
              </p>
            </details>
            <details>
              <summary>Can I upload my real bank statement?</summary>
              <p>
                This version is for practice with synthetic data only. It runs
                as a local, single-user application. Real customer use and
                public hosting require additional privacy, identity, security,
                and operational controls.
              </p>
            </details>
          </section>
          <section className="about-boundary">
            <h2>Practice with confidence. Review with care.</h2>
            <p>
              The current version is a working local demonstration, not a public
              financial service. Use fictional data, question uncertain results,
              and keep the supporting evidence in view.
            </p>
          </section>
        </div>
      </div>
      <footer>
        Ledger Review · Built for explainable cash-flow review · Practice data
        only
      </footer>
    </main>
  );
}
