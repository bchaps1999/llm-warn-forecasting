# Data and artifact inventory

`data/` is Git-ignored. The tracked [source manifest](../data/source_manifest.csv) lists every raw file with hash and line count. Row counts below are line counts minus the header; embedded newlines in quoted fields can make them differ from parsed record counts. Hashes recorded 2026-10-02.

## Source data (`data/raw/`)

| Source ID | File | As of / retrieved | Lines − 1 | SHA-256 | Origin and limitations |
|---|---|---|---|---|---|
| `layoffdata_warn_2025_11_07` | `warn_raw.csv` | file date 2025-11-07 | 76,534 | `a335a53362e8e58b553b0442ccf808224ba236c2dae4cf109801036ffb370812` | LayoffData.com (Arain 2025) WARN export. Retrieval URL and export date not recorded. Industry mostly missing. |
| `layoffdata_warn_2025_11_30` | `warn_raw_2025.csv` | file date 2025-11-30 | 4,159 | `141256af4d131b87db10c5f05df3b20013330eb083d77b0ff8ffde1588991e80` | Supplementary 2025 export; contains received dates as late as 2026-02, so check how it is merged. |
| `ces_state_sector_monthly` | `ces_monthly_interpolated.csv` (not read by current code; `get_ces_data.py` uses the BLS API) | file date 2025-11-19 | 16,920 | `a31b091ab2897ec724b080512ad614106a2cdec578c62e92cf7abfcd51e50ef1` | State × CES super-sector employment; builder (`get_ces_data.py`) uses current-vintage BLS data. "Interpolated" method not documented. |
| `kl_factor_2025_11_14` | `kl_factor/WARNData_NSA_20251114.csv`, `kl_factor/WARNFactors_20251114.csv` | 2025-11-14 | 442; 352 | `4cda7619e4b244d63a7572e17fa4e85393a725fe22f0ad14948d287b835c93e8`; `25dbe2d559fd926e6d1706760bcae4d7f89ed7be1e0330dd451aef9847d25184` | K&L monthly state WARN input and published factor (Cleveland Fed). Used only as a benchmark. |
| `kl_jae_replication` | `kl_replication/` | downloaded with the JAE paper | — | not hashed | K&L replication package: code, real-time WARN vintages 2020-01..2021-12, ALFRED vintages of UNEMPLOY, CE16OV, UEMPLT5, USPRIV, ICSA. |
| FRED series | not stored | fetched live at run time | — | — | UNRATE, UEMPLT5, CLF16OV, USPRIV, ICSA. Current vintage only, so reruns can change results. Store a dated snapshot per run. |

## Derived data (`data/derived/`)

| Path | Built by | Notes |
|---|---|---|
| `clean/warn_clean.csv` (79,116 lines; `a4e86d23…cf07`) | `code/build/clean_warn_data.py` | Cleaned notices. Rebuilt 2026-10-02 (EXP-004); the earlier copy (`f83d4c62…`, 79,114) was stale and is lost |
| `clean/warn_clean_ind_enhanced.csv` (79,144; `c735bd1a…0b56`) | `code/build/classify/apply_model.py` (paid OpenRouter calls) | Adds LLM NAICS code and confidence. Not reproducible without paid calls; treat as frozen. |
| `clean/warn_companies.csv` (`05db410d…107a`) | `clean_warn_data.py` | Company list; rebuilt 2026-10-02 (earlier `9e19f414…` lost) |
| `clean/ces_data.csv` (168,144; `d82f68eb…65ad`) | `get_ces_data.py` | CES employment for weights |
| `aggregate/` | `aggregate_state_data.py`, `aggregate_sector_data.py`, `seasonal_adjust_series.py` | State, sector and SA monthly series used by the forecasts |
| `explore/` | retired exploratory scripts (see [code_retirement.md](code_retirement.md)) | Frozen; no current code writes it |
| `clean/warn_ind_validate.csv`, `clean/warn_ind_test.csv` | unknown | **Missing.** Needed to rerun EXP-001 tuning and test. |

## Retrieval and preservation

Raw files are not in Git. Keep a copy outside the laptop (e.g. cloud drive) and record its location here. FRED data should be snapshotted to `data/raw/fred/<date>/` by the forecast run so a rerun can reuse the same vintage.

## EXP-008 local warn-live snapshot (2026-10-02)

`data/raw/warn_live/2026-10-02/` preserves the local national gzipped export, source observations, v1.3 release manifest, replay candidate report and exception ledger, registry, health snapshot, rebuild contract and release note. Original checkout: `/Users/brendanchapuis/Projects/warn-live`, commit `39a59ae5c00c324e6aa655883fa1fddbc3347922`, clean at inspection. Hashes and physical line counts for CSV sources are in `data/source_manifest.csv`; parsed counts are in EXP-008 outputs. Local retrieval date differs from release date (2026-09-30).

The replay candidate and released export are distinct stages (the release adds a daily scrape). Candidate exception rows include repeated observations and version accounting, so they are not a lost-notice denominator. The older v10 coverage summaries were inspected but excluded: they belong to a superseded build containing third-party inputs. A current release hash match is checked by the inventory. Sources are profiled independently; no LayoffData/warn-live concatenation or entity matching is authorized by this inventory.

Notice, effective, agency-received and collection dates have different roles. `first_seen` after historical reconstruction does not establish earlier public availability. Source-level complete-year labels are retained as annual evidence, not inferred monthly zeros. No historical policy database has yet been assembled.

## EXP-009 frozen warn-live input (2026-10-06)

Local export copied byte-for-byte to `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz`: 88,305 rows; SHA-256 `bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73`. Source path `/Users/brendanchapuis/Projects/warn-live/data/exports/warn_notices.csv.gz` is mutable, so all subsequent preparation uses the frozen copy. 10,534 rows carry `naics_basis=source` and `naics_level=establishment` (eligibility for secondary diagnostic only, not audited truth). No implication of historical posting availability.

EXP-010 freezes public OpenRouter catalog and dedicated Jev endpoint responses under `data/raw/openrouter/2026-10-06-*.json`; source hashes are in the manifest. K&L pilot sources and parent-row selection are in `data/derived/classification/exp010_sources_grouped/`; pilot source SHA-256 `5f3e3ecec4e8b385fd1a4b8a3116f031739921f43b40ae760d708271ef77c816`. No new agency notices or labels were retrieved.

## EXP-012 K&L candidate audit (2026-10-06)

The existing 28 `2021m12update2/state_WARN/*/WARN_*_clean_NAICS.csv` source files now have individual hashes and physical line counts in the source manifest. Their original download date is unknown; 2026-10-06 is the audit date. Parsed counts and input/output hashes are recorded in each immutable matching bundle manifest. The existing LayoffData source has 76,393 parsed rows versus 76,534 physical lines minus its header; embedded newlines explain why these denominators differ. No raw files were changed or copied.

`data/derived/classification/exp012_match_candidates/` is the first offline build. Its numeric-only reference parser incorrectly treats K&L's named sector values as invalid; preserve that build with this correction. Named-sector normalization is a subsequent reference-only correction and must not change candidate links. Candidate snapshot IDs do not certify notice identity, date-role equivalence or establishment label units; they cannot replace the missing historical matched input.

Corrected reference parsing is frozen separately in `data/derived/classification/exp012_match_candidates_named/`. Source rows and candidate CSV bytes match the first build; references/audit/manifest differ explicitly. Complete parsed-count and source-hash evidence is in the bundle manifest; tracked summary is `output/reports/classification/exp012_match_summary.json`.

EXP-013 freezes refreshed 2026-10-07 public OpenRouter model pricing and Jev availability JSON under `data/raw/openrouter/`; source hashes are in the manifest. No agency notices or labels changed.

EXP-016: frozen current-version warn-live raw-extra sidecar `data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz`, 88,302 records, SHA256 a8a417556fba8e78445cab2a57d95cae41e79b61fd918c96ebfc4f77db868988. Read-only extraction aligned against immutable October6export; three missing export keys. Retrospective snapshot; not historical notice-date availability. See EXP-016 note and bundle manifests.

EXP019/020 frozen warn-live coverage context in data/raw/warn_live/2026-10-07-coverage/ (registry, annual/source counts, assessment and explicit limits). Source snapshot hashes are recorded there and in source_manifest. Current annual inventory reconciles88305admittedrows; unknowncompleteness is not zero coverage. No source notice data altered.

EXP020existingCES freeze data/raw/ces/2026-10-07-existing-history.csv,SHAd82f68eb44c9048246502aa1e3d4edc543de41c4eb0000dbef9ce6fd6b4365ad,168144rows,2000-Jan..2025-Aug; original retrievaldate unresolved. Newrecent BLSsnapshot planned; oldcleanfile untouched.

EXP020 BLSrefresh: data/raw/ces/2026-10-07-refresh.csv,7540monthlyrows/29states/13series perstate,2025Jan–2026Aug; SHA d32cdd3a4330e492f501d9fbea7f8c7b1a50b1053191532b502bfb8bdd852c06. All377requestedseriesreturned;19publicAPIrequests. Rawresponses/manifest in data/raw/ces/2026-10-07-responses. HistoricalCES before2025 plusrefreshed2025+ is an explicit vintage splice; no chain adjustment.580refreshedstate-months have ten-component sum matching TotalPrivate to3.64e-12thousand; overlapping historical revisions reach83.4thousand in a series-month. Do notdescribe fullsampleinputs as original-vintage pseudo-real-time.

## Worker-field support correction (2026-10-07; EXP-020)

The frozenwarn-liveexport has202Oklahoma notices, allwithmissingemployees_affected. Annualreference-datepresence alone thereforedoesnotestablishworker-basedsignalavailability. Worker-basedpanels now requireatleastoneselection-window reference-dated finite nonnegativeworkerrecord; zerocountsqualify. OKexcludedfrom28modern/12long panels. Sourceunchanged; allnotices/classifications retainedandexclusionaccountingpreserved. SeeDEC021 andthefirstpreservedcompositionfailureinEXP020.

## EXP-022 JOLTS vacancy snapshots

`data/raw/fred/2026-10-07-jolts-checked/` stores10national industry job-opening rate series (monthly NSA), FRED metadata and observations, retrieved2026-10-07. Exact titles and hashes checked; manifest records all files. `2026-10-07-jolts/` preserves the superseded first Finance/Insurance mapping. Current-vintage only; no joint state-industry vacancies. See EXP-022.

## EXP-024 four-group sources

`data/raw/fred/2026-10-07-four-groups/`:34monthly NSA FRED series with metadata and observations (11JOLTS openings counts,11national CES employment,12state retail CES employment), retrieved2026-10-07. Current vintage; manifest records hashes. Retail current vintage nested within frozen TTU denominator, caveat recorded.

## EXP-026 historical reconstruction source audit

Existing K&L state-month NSA workbook `data/raw/kl_replication/Sections4_5_62_Appdx/data_input/WARNData_NSA_20211230.xlsx`:383monthly rows,37states,1990Jan–2021Nov; actual DFM removes9states leaving28. Original retrieval date unknown; audited2026-10-07 and registered with SHA256. The original full-sample factor workbook is also registered. Warn-live snapshot remains unchanged (88305keys); conditional archive support is not certified completeness. No new network sources or raw modifications.

Historical CES extension: `data/raw/ces/2026-10-07-historical-extension.csv`,5568rows,1996Jan–1999Dec,9states/116returned NSA series; retrieved2026-10-07 from6 BLS requests. SHA256661ab7eb291a3bcdc0db9b64eb22c07441b9f3aff67e2dcd74678af663d1cb5e. All returned series have48months; FL mining/logging series absent and common-sector support must remain missing there. Immutable public responses and manifest in `data/raw/ces/2026-10-07-historical-extension-network-responses/`. First attempt blocked by sandbox DNS; successful retry used network permission. No paid calls.

Ragged CES refresh: `data/raw/ces/2026-10-07-ragged-fred-refresh.csv`,2860rows,143series/13states,2025Jan–2026Aug; current NSA BLS CES via FRED, retrieval2026-10-07T18:16:45Z. CSV SHA256b1137ae2c5f86c821ef7e08beeac087d256f2b0eab4ea68daaccde75867bf82a. Complete source metadata/observations and BLS-to-FRED identifier mapping in `2026-10-07-ragged-fred-resolved-responses/manifest.json`. Retrieved states CO MA MI MN MO MS MT ND NM NV SC TN VT (12additional;CO overlap retained in raw retrieval). BLS attempt stopped at daily limit (partial receipt preserved); first FRED attempt rejected BLS ID; canonical alias retry succeeded. All143series have20months; Gov/total-nonfarm not requested. Public diagnostic ID-resolution metadata and partial BLS manifest registered separately. No paid classification changes.

Distinct-state CES supplement: `data/derived/ces/exp026_ragged_refresh.csv`,2640rows/12states, excludes CO because220overlapping state/sector/month values are exactly identical to original BLS refresh. Adjacent manifest records both immutable parents and hashes. The raw13state FRED retrieval remains unchanged. Only the distinct-state supplement enters the final historical build.

EXP-027 macro extension: `data/raw/fred/2026-10-07-exp027/` includes FRED metadata/observations and manifest;120 newly retrieved1990–1999 monthly rows,321 parent rows preserved exactly. Final441-month SHA256 `6b74f34b3777bc91ed16f97e92038e7ca82b097e8b228baf10b4f197e11b95bb`. Retrieval date October7; mixed dated source vintages explicit.

## EXP-033 refreshed warn-live snapshot (2026-10-29)

`data/raw/warn_live/2026-10-29-7f7df8c/` freezes files read with `git show` from the warn-live remote `origin/main` at commit `7f7df8c` ("Daily scrape 2026-10-29": v1.9.1 release of 2026-10-22 plus daily collections). The local warn-live checkout had diverged (2 ahead, 7 behind) and was not modified. Export SHA-256 `e64c1a18c568201e0cc7e70c9d89a2fcc180327f8567c4315369c9cbb0a2db12`: 96,456 notices, 91 columns, unique `dedupe_key`, all 88,305 keys of the 2026-10-06 classification input retained, 8,151 new (mostly new 1999–2020 state archives). Also frozen: the register's coverage record (`coverage/`), source observations, notice links, states registry, v1.9.1 release manifest/notes, admission policy and the SQL dump `warn.sql.gz` (restored to a scratch SQLite file only to build the classifier evidence sidecar). Hashes in `SHA256SUMS` and `data/source_manifest.csv`. The register's completeness assessment is `unknown` for almost all state-years; its `known_source_gap` flag marks curated partial periods. Earlier snapshots remain unchanged.

### State SA macro snapshot (2026-12-01; EXP-038, DEC-032)

`data/raw/state_macro/2026-12-01/state_macro_sa.csv` (SHA-256 `14432e8e5d0b81f986086531857c872874c3ef0f647c0d2d602bfebe49439491`, 32,793 observations) freezes seasonally adjusted monthly state CES Total Private employment (`SMS<FIPS>00000050000001`, 16,422 rows, `2000-01`..`2026-10`) and SA state LAUS unemployment rates (`<ST>UR`, 16,371 rows, `2000-01`..`2026-10`, omitting Oct 2025 federal shutdown) across all 51 jurisdictions (50 states + DC), fetched via retired `code/build/get_state_macro.py` from FRED with immutable raw metadata/observation JSONs in `data/raw/state_macro/2026-12-01/raw/`. Current-vintage snapshot for EXP-038 in-sample state-panel mechanism checks.

### National SA sector CES snapshot (2026-12-01; EXP-040/041, DEC-033/034)

`data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv` (SHA-256 `dc046e1093a1fa90f8139540ec1907df8f10b19bfe432c42c1512ea2b7656902`, 442 monthly rows, `1990-01`..`2026-10`) freezes 14 national seasonally adjusted monthly CES payroll employment series (`USPRIV`, `USGOOD`, `CES0800000001`, `USMINE`, `USCONS`, `MANEMP`, `USTPU`, `USTRADE`, `USINFO`, `USFIRE`, `USPBS`, `USEHS`, `USLAH`, `USSERV`, Thousands of Persons) fetched via `code/build/get_sector_ces.py` from FRED, with exact additivity verified (`max_abs_gap_2way_thousands = 0.0`, `max_abs_gap_4way_thousands = 0.0`). Immutable raw JSON responses and manifest live in `data/raw/fred/2026-12-01-sector-ces/responses/`.

### ALFRED real-time CES revision histories (2026-12-02; EXP-042, DEC-035)

`data/raw/fred/2026-12-02-alfred-sector-ces/` freezes full ALFRED revision histories (`realtime_start=1990-01-01..9999-12-31`) for `USPRIV` (446 vintages, SHA-256 `5304dbcc…6990`), `USGOOD` (444 vintages, SHA-256 `3d43a4ee…ad1a`), and `CES0800000001` (189 vintages starting `2011-03-04`, SHA-256 `fc41f8b8…eab1`), fetched via `code/build/get_alfred_sector_ces.py`. Exact additivity (`max_abs_gap_thousands = 0.0`) holds across all 189 vintages where `CES0800000001` exists; prior to `2011-03-04`, `Services = USPRIV - USGOOD` reconstructs real-time Services payrolls identically.

### Current active derived data (`data/derived/`)

- `classification/exp016_benchmark/labelled/`: 1,152 K&L-matched benchmark notices (831 employer groups; EXP-018).
- `classification/exp034_combined/predictions.csv` (SHA-256 `9c932a4b147a4a74aa8bc4bd3755b11d7d7610bdfdd50762a23d96b4cd19fa35`): complete 96,456-notice Jev 1.13 probability predictions combining EXP-019 and EXP-034.
- `forecast_sources/exp036/{sources.json,coverage_limits.json}`: hashed historical forecast manifest (EXP-036 through EXP-041).
- `ces/exp026_ragged_refresh.csv`: 12-state CES employment supplement used by `forecast_sources/exp036/`.
