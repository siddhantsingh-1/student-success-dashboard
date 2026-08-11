# Student Success & Retention Dashboard

A static, single-page analytics dashboard for a university academic support office, built to look and
behave like a real BI tool: filterable KPIs, cross-filtering, cohort/retention charts, an automated
insights panel, and an accessible table-view fallback. Vanilla JavaScript, [D3 v7](https://d3js.org/)
from a CDN, no framework, no build step.

## ⚠️ Synthetic data disclaimer

**Every record in this dashboard is randomly generated.** `data/cohorts.json` contains no real student,
applicant, or institutional data of any kind — it is produced entirely by `data/generate_data.py` from a
fixed random seed. No FERPA-protected information, or any other real educational record, was used to
create, inform, or validate this dataset. Any resemblance between the numbers shown here and a real
institution's actual retention rates is coincidental (the generator was tuned to land in a plausible
range for demonstration purposes, nothing more). This disclaimer is also shown in the page header and
footer so it's visible wherever someone lands on the dashboard.

## Running it

This is a static site — no build, no bundler, no `npm install`. It only needs to be served over HTTP
(not opened as a `file://` URL, since browsers block `fetch()` for local files):

```bash
cd student-success-dashboard
python3 -m http.server 8000
# open http://localhost:8000
```

## Files

| File | Purpose |
|---|---|
| `index.html` | Page structure: header/disclaimer, filter bar, KPI row, insights panel, table view, 4 charts, footer |
| `style.css` | All styling: design tokens (light/dark), layout, chart chrome, accessibility helpers |
| `app.js` | All behavior: data loading, filter state, KPI math, insights/statistics, 4 D3 charts, CSV export |
| `data/generate_data.py` | Reproducible synthetic data generator (seeded) |
| `data/cohorts.json` | Generated output, committed so the dashboard runs without a Python step |

## Regenerating the data

```bash
python3 data/generate_data.py
```

This requires `numpy` (`pip install numpy`). The script uses `numpy.random.default_rng(SEED)` with
`SEED = 42` hardcoded at the top of the file — running it twice produces byte-identical output, and
changing `SEED` (or any of the tunable parameters just below it, like cohort entry sizes or the
per-program retention coefficients) produces a different-but-reproducible dataset. The script writes
directly to `data/cohorts.json`.

The generator produces roughly 4,000 synthetic student-*term* records (currently 4,109 — see "how the
data is structured" below for why it's "roughly" rather than exact) across 6 terms (Fall 2022 – Spring
2025), 5 program areas, with a first-generation flag, credit load, midterm alert count, advising
appointments, tutoring hours, term GPA, and a `retained_next_term` outcome, plus a few extra fields
(`alert_raised` / `outreach_made` / `appointment_attended`) that back the intervention-pipeline funnel.

### How the data is structured (not just noise)

Each student-term's retention outcome is drawn from a logistic model, not sampled independently of
everything else:

- **Advising appointments** and **tutoring hours** have a positive coefficient on retention.
- **Midterm alerts** have a negative coefficient.
- All three coefficients are set **differently per program area** — advising matters roughly 3x more
  for Undeclared/Exploratory students than for Health Sciences students, for example — so the
  program-area breakdown chart has a real, differentiated story instead of five bars that only differ
  by baseline noise.
- A persistent per-student random effect ("persona") creates realistic within-student correlation
  across terms, so a given student's terms aren't independent coin flips.

Because retention is simulated as an actual student-by-student survival process (a student who isn't
retained stops generating rows), the total record count falls out of the simulation rather than being a
round number picked in advance — this is also why editing the entry-cohort sizes or the retention
coefficients in `generate_data.py` will change the final row count.

## Four design decisions that mattered most

**1. A "data through term X" cutoff, not a single-term selector.**
The term filter scopes every chart to *all terms up to and including* the selected one, rather than
isolating one term. This is what makes the KPI "term-over-term" deltas well-defined (current = the
cutoff term, prior = the term before it) while still giving the cohort-trend line chart and the
advising/retention scatter enough data points to be meaningful — a single-term selector would have
collapsed the trend chart to one point per line.

**2. Full redraw over incremental D3 joins.**
Every chart function clears its container and redraws from the filtered array on every `render()` call,
rather than using D3's enter/update/exit pattern to patch the existing DOM. At ~4,000 rows this costs
nothing perceptible, and it means every chart is trivially guaranteed to be consistent with the current
filter state — there's no class of bug where a stale DOM node reflects yesterday's filter selection.

**3. Baking causal structure into the generator instead of decorating random data.**
The brief asked for effect sizes that differ by program area, so the generator's logistic model *is* the
source of truth for what the dashboard finds — the Pearson `r` shown on the advising/retention chart and
the two-proportion z-tests in the insights panel are measuring a real (simulated) relationship, not
describing noise as if it were signal. This made it possible to tune the generator's coefficients until
the resulting numbers looked like a real registrar extract, then let every downstream chart and stat
derive from that same ground truth.

**4. Accessibility as a first-class output, not a pass at the end.**
Every hover-only interaction (chart tooltips, cross-filtering) has a keyboard/focus equivalent that
shows identical content — every data point, bar, and dot carries `tabindex="0"` plus an `aria-label`,
and focusing it shows the same tooltip a mouse hover would. The insights panel and the table-view toggle
exist specifically so nothing on the dashboard is *only* reachable by parsing an SVG: the same numbers
are available as plain English sentences and as a plain HTML `<table>`. Contrast ratios for every text
token were computed against the WCAG 2.1 formula (not eyeballed) and two tokens were adjusted to clear
4.5:1 as a result — see the comments in `style.css` around `--text-muted`, `--accent-text`, and
`--critical-text` for the specific numbers.

## Accessibility notes

- **Keyboard navigation**: every filter control is a native `<select>`, `<button>`, or `<input>`. Chart
  marks (line-chart points, scatter dots, program-area bars, funnel bars) are focusable
  (`tabindex="0"`) with `Enter`/`Space` activating clickable ones (cross-filter bars, the sortable axis
  title) and focus showing the same tooltip a hover would. A "Skip to dashboard content" link is the
  first focusable element on the page.
- **ARIA**: each chart's `<svg>` carries `role="group"` and a dynamically generated `aria-label`
  summarizing what it shows (chart type, series count, current sort/correlation where relevant) so it
  reads sensibly on its own. Individual marks carry their own `aria-label` with the specific value.
  Landmarks (`aria-label` on the filter bar, KPI row, chart grid) and live regions (the chip row and the
  insights list use `aria-live="polite"`) are used so screen-reader users get the same "this changed"
  signal a sighted user gets from a chart redrawing.
- **Table view**: the "View data as table" button in the filter bar toggles an accessible `<table>` with
  a `<caption>`, `<th scope="col">` headers, and one row per currently-filtered student-term — the exact
  same data every chart and the CSV export are drawing from, never summarized or truncated.
- **Contrast**: verified with a WCAG 2.1 relative-luminance script (not eyeballed) against both the
  light (`#fcfcfb`) and dark (`#1a1a19`) surfaces. All body/label text clears 4.5:1; the categorical
  chart palette clears the dataviz skill's CVD-safety and lightness-band checks (validated with
  `validate_palette.js`) but three hues (aqua/yellow/magenta) fall under 3:1 against the light surface by
  design — the mitigation is that those hues are never load-bearing on their own: every chart using them
  has a legend, direct labels, and the table-view fallback.

## The Insights panel

The panel above the charts computes plain-English findings live from whatever is currently filtered —
nothing in it is a hardcoded sentence with numbers substituted in. For each candidate finding (advising
engagement gap, midterm-alert gap, program-area spread, first-generation gap) it:

1. Splits the filtered records into the two groups being compared (e.g., 0–1 vs. 4+ advising
   appointments).
2. Requires at least 20 student-terms in each group — below that it reports "not enough data" rather
   than a noisy statistic.
3. Runs a two-proportion z-test (pooled variance, two-tailed) comparing the groups' retention rates,
   using a standard closed-form (Abramowitz & Stegun) approximation of the normal CDF for the p-value —
   see `computeInsights()` / `twoPropZTest()` in `app.js`.
4. Labels the finding "Significant" or "Not significant" at p < 0.05, and states the actual p-value.

Some findings are omitted entirely rather than shown with a caveat — e.g. the first-generation
comparison disappears when the "first-generation students only" toggle is on, since there's no
continuing-generation group left to compare against; the program-area spread finding disappears when
cross-filtering has narrowed the selection to a single program.

## If this ran against real student records (FERPA)

This dashboard's entire architecture assumes the data is public and harmless — a static JSON file
fetched client-side, no login, no access control, a one-click CSV export of every visible row. None of
that is acceptable once the data behind it is real, FERPA-protected student information. At minimum,
moving this from a demo to production against real records would require:

- **No public static JSON.** `data/cohorts.json` would need to move behind an authenticated backend
  with row/column-level access control — a browser DevTools "Network" tab is not an acceptable place for
  student records to sit in plaintext, and a CDN-cacheable static file has no way to enforce "this
  advisor can only see their own advisees."
- **Small-cell suppression.** Several views in this dashboard already group by program area × first-gen
  status × term, which for a real institution could isolate groups small enough (2-3 students) to
  become individually identifiable. Real data would need a minimum-n threshold (a common standard is
  n ≥ 10 or n ≥ 20) below which a cell is suppressed or aggregated rather than shown or exported — the
  `MIN_GROUP_N = 20` threshold already used for the insights panel's statistical tests would need to
  become a suppression rule applied everywhere, including the charts and the table/CSV export.
  De-identification alone is not sufficient once other dimensions (program, cohort term, first-gen
  status) are crossed — that combination can re-identify someone even without a name attached.
  - **No raw student identifiers client-side.** `student_id` here is a synthetic, meaningless label; a
  real system would need to ensure whatever identifier reaches the browser can't be joined back to a
  directory-information system by anyone without a legitimate educational interest, and audit-log who
  accessed which students' data and when — FERPA requires institutions to be able to answer that.
- **A legal basis for each view.** FERPA permits disclosure to school officials with a "legitimate
  educational interest," but that's a per-person, per-purpose determination, not a blanket "anyone with
  a login sees everything" — the current all-or-nothing filter model (toggle any program, any cohort,
  export any slice) would need real role-based scoping.
- **Consent and retention policy for the underlying data**, plus encryption in transit and at rest,
  neither of which is a meaningful concept for a file this demo ships in a public git repo.

None of this is implemented here, deliberately — this dashboard is a design/demonstration artifact, and
adding real access-control scaffolding around fake data would be its own kind of misleading.
