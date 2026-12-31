# Ledger Review design system

Mode: Operate for workspace, Read for About. Reference-led replacement authorised by the user. See docs/ui-design-references.md.

Palette: ink rail #1e2030, canvas #f5f5f9, paper #ffffff, violet action #6554c8, light violet #b7a7f4, chart inflow #8a75d7 and outflow #d6cdf0, ink text #232536. Body and small labels retain readable contrast. Data-quality status uses green/amber with visible text.

Layout: white app header, practice boundary banner, 264px ink workspace sidebar, flexible data content. Four backend financial estimates share a white summary strip; paired monthly bars appear above the evidence-linked ledger. On narrower screens the strip becomes two columns, navigation stacks, and tables scroll inside their boundaries. About uses an ink introduction and a text index beside plain-language content.

Type: system workhorse UI sans; tabular monetary values; title 29px, summary numbers 25px, section title 18px, ledger body 13px. Base body 15px. Actions use 44px targets. Focus remains visible. Financial amounts are strings; the browser does not calculate underwriting math.

Interaction: user-triggered sample import opens a real synthetic statement. Chart-month buttons inspect its evidence. Existing filters, raw-row inspection, category correction history, and browser-history navigation remain functional. Synthetic-only limits remain visible.
