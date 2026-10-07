# EXP-019 — Full warn-live rich-input classification

**Status:** complete; independently verified. **Purpose:** exploratory production build. **Date:** 2026-10-07.

## Question and design

User authorizes scaling and classifying all notices within cumulative $10 budget. Freeze source `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz` (88,305 unique dedupe IDs, SHA bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73); aligned raw-extra snapshot `data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz` (SHA a8a417556fba8e78445cab2a57d95cae41e79b61fd918c96ebfc4f77db868988). Use unchanged Jev1.13 label-only criteria, source-only rich evidence, 20 probabilities/hard argmax, no industry priors/calibration/abstention. Classify every source row; downstream date/scope/amendment/coverage exclusions are recorded separately. Unknown workers are not fabricated. Preserve all prior data and predictions.

Existing serial runner rewrites every receipt/response/checkpoint at each attempt; it must be strengthened before an88k run. Production adapter must support rich inputs without K&L matching. Reuse only exact packet/request-identical completed results from EXP018 with frozen response/transform/provenance, never company-level answers or labels. Journal durable per-attempt reservations and responses; enforce global cumulative cost plus unknown/in-flight caps, bounded concurrency, no blind resending of unresolved attempts, stable resume identity, periodic atomic exports. No new matching/label repair.

## Planned checks

Export hash/rowcount/ID uniqueness; raw-extra alignment/missing/conflicts; benchmark-production packet/request equality; mask/code leakage; missing fields and request sizes; journal crash/timeout/resume/locking/settled budget/concurrent reservations; scaling batch replay tests; failure/missing worker accounting; reused/new prediction reconciliation; read-only source ingestion; classify current records without blanket excluding current_version>1. Classifier failures remain visible; no abstention or outcome-guided acceptance. Code committed before source build/live run. Independent infrastructure and final receipt/output reviews.

## Budget and execution

Authorized cumulative $10, prior accounted $.172146246, remaining $9.827853754. Approximate full-source cost at observed benchmark rates $5.2, not guaranteed. Exact per-call cap and production allocation must be recorded after current public pricing check and request inspection. No new sources or paid model calls yet. Code commits, exact commands, source/output hashes, attempt/reuse counts, failures/costs and verification follow.

Production adapter milestone: common rich_packet helper now constructs identical evidence for matched and unmatched source rows; allexportrows retained and allreferencesunlabelled. Full126tests pass beforecommit; no modelcalls. Historicalserialrunner unchanged. Scalingplan:8HTTPthreads/singleSQLitecoordinator WAL/FULL/lock, nano-dollarrollingaccountingknownplusunknown/inflightcaps, rawresponseandoutput durability, no blind ambiguousretry, exactrequestvalidatedreuse, periodicexports. Independentinfrastructurereview precedes paidlaunch.

## Production infrastructure milestone

Prepared88305 unique rich source-only packets at code0fa71885d813d4be82afa28e84c57d637c904c7b. Checks:1152/1152 benchmark packets identical; maximum canonical request8120bytes,0 above24000byte guard. Worker count missing1813; raw alignment86337 aligned/1965 conflicts/3absent, conflicting raw extras excluded.

Single locked SQLite WAL/FULL coordinator,8 HTTP workers, durable reservation before dispatch, raw response/prediction/usage atomic settlement. No automatic ambiguous resends; exact prior request+parser+receipt+reparsed output reuse only. Served version pinned to typesafe/jev-1.13-20260917. Unchanged labels prompt/1600tokens/probability contract. Known reported nonnegative usage settles reservations, unknown holds cap. Ten consecutive failures or auth/model/cost violations halt;429cooldown.

Allocation: cumulative USD10 approved; prior accounted USD0.172146246, local rolling allowance9.5 and per-request cap0.0015. Canary100 new attempts, then same frozen run resume pending up to88305totalattempts. Existing1152 benchmark predictions may reuse atzero new cost only after exact verification. No employer cache or label leakage. Implementer reports138 offline tests pass; primary and independent review before paid launch.

Independent infrastructure review cleared100-request canary after fixed project-wide persistent registration prevents duplicate production allocation, and successful/reused responses require allowed served-model identity. Primary reruns journal tests and repository hygiene before commit. Full initial suite138passed; project-lock/model guard tests added afterwards. No paid calls yet.

## Canary and continuation

Infrastructure codeec6c6ed96211d0ffe1a503ec99d6481765d1d2a0,12journaltests and10hygienetests passed. Independentreview cleared frozen model identity/project-wideallocation fixes.
```sh
.venv/bin/python code/build/classify/apply_production.py --bundle data/derived/classification/exp019_warn_live --output output/tables/classification/exp019_jev_full --reuse-run output/tables/classification/exp018_jev_full --reuse-bundle data/derived/classification/exp016_benchmark/labelled --model typesafe/jev-1.13 --served-model typesafe/jev-1.13-20260917 --prompt-profile labels --max-tokens 1600 --max-request-bytes 24000 --workers 8 --budget-usd 9.5 --project-budget-usd 10 --prior-spend-usd .172146246 --max-call-usd .0015 --execute --max-requests 100 > output/reports/logs/exp019_canary.log 2>&1
```
100/100newresponses valid,100knownusage,only expectedservedversion,20classvectors/argmaxcontractpassed; USD0.005604060newcost.1152priorresponsesverifiedreused,87053pending. Frozenidentity2d96fbd65d2162121d0d0323766a77280ce1f6158262c7707d7253c38266728f.

Continuation used the identical command/settings with `--max-requests 88305`, log output/reports/logs/exp019_full.log. No repeated benchmark requests. Rawresponse+cost authoritative in output/tables/classification/exp019_jev_full/journal.sqlite3. Results follow after completion.

Independentcanaryrecomputation: first100nonreusedjobs/ordinals0–99,100valid expectedmodel;133430inputtokens×USD0.000000042=USD0.005604060, matches usage/receipts/accountedcharges.20sectorvectors/operationalargmax independently reconstructed:85unchanged,14hundredthroundingprojections,1floatingpointnormalization. No fitted probabilityadjustments; transformations are frozen parser behavior.

## Provider credit halt — 2026-10-07

Fullcontinuation stopped safely(exit2) at63329newvalidresponses+1152verifiedreuses=64481validof88305.18requests returnedHTTP402Insufficientcredits;23806notices remainpending. Frozenjournalidentity unchanged, no auto-retries/refunds/costreleases. All18caps0.027 retained becauseusage absent. Independentlyrecomputed ledger:knownnewcost3.600783900+unknowncaps0.027+prioraccounted0.172146246=3.799930146;projectUSD10remaining6.200069854. Reports exp019_credit_halt_reviewed.json pluscurrentjournal/exports.

Read-only GET /api/v1/credits succeeded200withremainingaccountcredit approximately -USD0.01140759; this is shared provider account funding, not this project'sbudget. No paidmodelcalls inthischeck. Primary shouldhavecheckedaccountbalancebeforescale-up; addverifiedpositivebalance preflight beforeauditedcredit-halt reset. Providerdocumentation: https://openrouter.ai/docs/api/api-reference/credits/get-remaining-credits . Userasked asynchronouslytofundaccountorstop; no fundingreplyyet. Do not reset/resumeuntil funding restored.

Expectedremainingserviceconsumption approximately USD1.5–2, safelywithinprojectceiling. Onlypendingnotices mayresume;18declinedrecordsremainfailed/reserved unlessseparatelyreviewedmanualrecovery authorizes another attempt andkeepsoldreceipts/caps. Nevermarkpending/failedrowsasclassified orrunfullsignalbuilderonthispartialexport.

Safe resume procedure prepared/tested, not executed:
```sh
.venv/bin/python code/build/classify/clear_credit_halt.py --run output/tables/classification/exp019_jev_full --funding-restored --reason 'User restored provider funding; continue original USD10 campaign'
```
Requires explicitfundingassertion plusfreeverifiedpositiveGETcreditbalance; exclusivelylocksproject/run, validatesfrozenidentity/schema/402-onlyerrors/accounting, andclears halt/counter inoneFULLtransaction withdurableauditevent. Jobstates/rawresponses/receipts/charges/unknowncaps stayunchanged; no refund/retry/modelcall. Frozenproductionrunnerbytes/hash areunchanged. Thenrepeat original fullcommandonlytoresume pendingrows. Header/docsidentifyfreeaccountnetworkrequestandkeyhandling.13syntheticrecoverytests passed beforefinalreview/fullsuite. Actualcredit-halt clearances:0.

Finalrecovery verification:15mockedrecoverytests pass; fullsuite173passes afterstrictlimit_sourceopenrouter_credits guard inparsed/raw-string envelopes, withactualsaved18/18errorsrecognizedreadonly. Independentcode reviewclear; helper notexecuted. Originaljournalbytehash equalsstoredSHA6002247cfe9559bf3ba101a0934fdade5a5f29c6470fa83be8dd2e3a31f0d167; resumeidentitypreserved.

## Funded continuation — 2026-10-07

User confirmed USD10 account credits added. This restores provider funding; cumulative project authorization remains USD10. At code cd5fbb47b644ab32ed992f1cecb9d21bef70948c, executed audited clear_credit_halt with --funding-restored and reason “User replenished OpenRouter credits on 2026-10-07; continue original USD10 campaign”. Free GET verified USD9.98859241 available; log output/reports/logs/exp019_credit_recovery.log. Transaction preserved all jobs, receipts, caps and accounted costs, cleared only halt/counter, and made zero model calls. Then repeated exact original full command above with --max-requests88305, logging to output/reports/logs/exp019_funded_resume.log. Original18 confirmed credit declines remain failed/reserved pending separately reviewed manual recovery; no automatic retry.

## Planned manual credit-decline recovery

Independent reviewer recommends a sequential one-packet recovery, held under existing project/run locks after all pending work ends. New recover_credit_declines entry point retains original18unknown caps, creates a durable additional USD0.027reservation, verifies exact original packet/request hashes against serial dry runs, then sends one identical request per confirmed HTTP402/openrouter_credits decline. Reparse each raw reply, check exact servedmodel/usage/transform/argmax before next send; abort on failure. No auto-resume or new production registration. NEW merged88305prediction export requires all statusescompleted, preserves other predictions field-for-field and saves original/recovery receipt lineage. Inputs and old failure journals are never rewritten. Planned command after reviewed code commit:
```sh
.venv/bin/python code/build/classify/recover_credit_declines.py --run output/tables/classification/exp019_jev_full --bundle data/derived/classification/exp019_warn_live --output data/derived/classification/exp019_credit_recovery --expected-failures 18 --execute > output/reports/logs/exp019_manual_recovery.log 2>&1
```
Fullsignal input willbe data/derived/classification/exp019_credit_recovery/predictions.csv after verified complete recovery. Six synthetic tests cover immutable parent/cost reconciliation, dry-run no sends, model mismatch, pending parent, exact requests and reparsed-vector mismatch. Additional independent code review and hygiene precede execution.

Recovery review added fixed persistent .production_budget.credit_recovery.jsonregistration underglobalprojectlock beforeanysend, preventing repeatedallocation inotherdestinations aftersuccess/interruption. Recomputedserialfingerprint fromsubsetmetadata/packet/checkpointconfig andexactpredictionIDs/currentimplementationhashes; nullusagekeepscap. Elevenoffline tests pass, includingduplicatecampaign, nullableusage,fingerprint/idcorruption, insufficientbudget andnoncreditrejection. Originalpaidrunnerfilesunchanged.

Fundedcontinuation encounteredoneadditionalHTTP502HTMLBadGateway response for ebaf7be9a46d26b0381a3f12b175706ceecd4e6c, withunknownusage/fullUSD0.0015capretained. Extend boundedmanualrecovery onlytoexplicitreviewedgatewayID via --gateway-failure-id; allothertransportfailuresrejected. Expectedfailures19, extrareservationUSD0.0285. Originalreceipt/rawerror/capremainimmutable; maybe-billedrequestcapisnotrefunded. Revised plannedcommand replaces --expected-failures18 with19 andadds --gateway-failure-id ebaf7be9a46d26b0381a3f12b175706ceecd4e6c. Singlecontrolledidenticalrequest, noautomaticretry; test unreviewed502rejected/explicitreviewed502allowed.

Fundedproductionfinished exit0 at a0bf64ff7626591dac3a08f98efd08ede4634fb4 (unchanged frozen request/journalimplementation).87153newattempts:87134completed,19failed;1152exactreuses gives88286valid/88305. No pending/inflight jobs. LocalaccountedUSD4.988959014; cumulativeUSD5.161105260, including19unknowncapsUSD0.0285. PrimarySQLreconciliation matchedsavedsummary; addingmanual19caps givesworstcaseUSD5.189605260<USD10. Frozencheckpointreport output/reports/classification/exp019_funded_production_complete.json records summary/predictionhashes. Systemmemoryfree46%afterexit. Reviewerclearedexplicit502exception andfinalrecoverychecks; actualrecoveryfollowsnextmilestonecommit.

## Complete manual recovery and full-source export

At752d4b0d2e4e83a2e09a2a7a3e39a77e76ef0df8 executed revisedexactcommand (--expected-failures19; --gateway-failure-id ebaf7be9a46d26b0381a3f12b175706ceecd4e6c), logoutput/reports/logs/exp019_manual_recovery.log. Exit0:19/19single recoveryattempts completed; identicalrequests, pinnedservedmodel, rawreparse/usage/cost/fingerprint/IDchecks passbeforeeachnextsend. Original19failures/rawreceipts/capsleftunchanged. NewcostUSD0.001062306;88305uniquecompleted predictions atdata/derived/classification/exp019_credit_recovery/predictions.csv, SHA0084700aefe364522b5e21b14e6af2cd20a715ef749e9a5187ba50de723aee00. LineageSHA3f34223fceb68648564208f25b31332182ea4b779fd7e40bfaa6a784979c845b. Separatefixedrecoveryregistrationpreventsduplicateexecution. CumulativeUSD5.162167566 (known5.123667566+unknownallowances0.0385), remainingUSD4.837832434. Newpaidattempts87072including19manualrecoveries; cumulative89018including1946priorattempts.1152exactbenchmarkreuseszerocharge. Finalreportoutput/reports/classification/exp019_complete_classification.json; independentfinalreceipt/mergeverificationfollows.

Independent final review passed: 88,305 unique source IDs, all completed; 88,286 original predictions preserved field-for-field; 19 recovered results verified against identical requests, pinned model, reparsed probabilities and receipt lineage. Costs recomputed independently: known USD5.123667566 + retained unknown caps USD0.0385 = USD5.162167566, leaving USD4.837832434. Prediction hash matches above. Saved review: output/reports/classification/exp019_independent_review.json.
