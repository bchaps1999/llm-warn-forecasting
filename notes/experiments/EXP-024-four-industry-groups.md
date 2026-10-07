# EXP-024 — Four industry groups and national vacancies

Exploratory; planned2026-10-07. User requests long-history plots for proposed fixed four-way split with JOLTS. Preserve12-state EXP-020 sample/masks; no state redesign or model refits. Groups: production/distribution21,22,23,31–33,42,48–49; information/business51–56; consumer44–45,71,72,81; education/health61–62. Exclude11/92 unchanged. Retail crosses existing TTU boundary: allocate workers from frozen notice probabilities, download retail employment for selected states, split existing TTU denominator into retail and residual. Record vintage caveat (current retail versus frozen broad sector employment) and require positive residuals; conserved employment across groups. Use national NSA CES employment and JOLTS openings levels for group vacancy100*sumJ/(sumE+sumJ). Do not average rates or infer employment from rounded JOLTS rates. Use exact metadata titles and common nonmissing dates. Save dated immutable FRED sources. Show4panel standardized trailing12month overlays and original-rate panels, full raw/monthly support. Checks: worker/denominator conservation, no filling missing inputs, exact group mapping, weighted-rate identity, metadata, hashes, direct recomputation, plot inspection, hygiene. No paid calls. Agent review currently unavailable at thread limit; separate arithmetic required.

Implementation hygiene initially failed because a README insertion split a table row; first code commit inadvertently preceded the correction. Corrected index without changing numerical code, then reran hygiene. Full command logged at output/reports/logs/exp024_four_groups.log.

First numerical run exited0: all2351state-months retained; worker/denominator conservation and source-notice totals pass. Independent raw probability and national source arithmetic reproduces all4groups, smoothing and normalization. Plot inspection found long rate-axis labels overlapped vertically; shorten labels and redraw into NEW exp024_checked outputs using the same frozen snapshot. First output exp024_four_groups preserved.

## Completed checked output

Code revision 26cd55ac26495dde564910d72cc01d33857c5d68; fetch command:

```sh
MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/plot_sector_vacancies.py --signals output/tables/signals/exp020_worker_complete --snapshot data/raw/fred/2026-10-07-four-groups --output output/tables/vacancies/exp024_four_groups --figures output/figures/vacancies/exp024_four_groups --four-groups --fetch
```

Checked redraw: same command without --fetch, replacing both output suffixes with exp024_checked. Both exit0, logs under output/reports/logs. No FRED forecast origins/horizons; current-vintage descriptive source retrieval2026-10-07.34FREDseries saved, exact metadata checked. Source/output hashes and code commit in checked summary.json.992monthlygroup rows,9404state-group cells; all2351baseline cells retained. Independent raw probability/source-level/group-rate/pooling/smoothing/normalization/hash checks pass (exp024_verification.json);197fulltests and10finalhygiene pass. Separate agent review unavailable at thread limit. Figures inspected; original unit axis-label overlaps corrected in new immutable output. First and checked CSVs compared byte-identically.

Interpretation and caveats in output/reports/vacancies/exp024_results.md: national/state mismatch, current retail denominator vintage, ownership/smalllogging scope and pandemic-dominated standardization. Next: jointly refreshed denominator vintages and real-time monthly interaction specification if proceeding to inference. No factor or classifier changes.
