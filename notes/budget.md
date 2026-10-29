# Paid model-call budget

User authorization, 2026-10-06: “the budget for this project is $ 5”. This is a cumulative cap for future paid calls from this approval, not per run; previous offline EXP-009 incurred zero model charges. Only the primary agent sends requests.

## EXP-010 allocation and final execution ledger

Reserve up to $0.01 per attempted request, charged conservatively even on timeout or absent usage. Two one-notice preflights plus 100 notices per backend: 202 attempts, allocation $2.02; unallocated $2.98. One attempt per notice; no automatic retry. A failed preflight stops that backend pending diagnosis. Runs are serial. Do not spend unallocated funds in this experiment without recording another allocation first. Provider billing is not capped by an application reservation; checked request/price bounds give substantial headroom.

| Backend | Model | Allocated USD | Attempts | Reserved USD | Reported USD | State |
|---|---|---:|---:|---:|---:|---|
| Jev | typesafe/jev-1.13 | 1.01 | 101 | 1.01 | 0.003766224 | complete |
| Chat | openai/gpt-4.1-mini | 1.02 | 102 | 1.02 | 0.048243600 plus unknown first preflight | complete |

Prices retrieved 2026-10-06: Jev input $0.042/million, output $0; GPT-4.1-mini input $0.40/million, output $1.60/million. Request size <=4,096 bytes; chat output <=1,200 tokens. Jev serves decisions with 32,000 context limit. $0.01 exceeds even Jev's entire advertised input-context charge and conservatively bounds these chat inputs/outputs. Public snapshots in data/raw/openrouter; no account secrets retained. Price sources: [chat catalog](https://openrouter.ai/api/v1/models) and [dedicated Jev endpoint](https://openrouter.ai/api/v1/models/typesafe/jev-1.13/endpoints).

2026-10-06 protocol correction: allocate an additional $0.01 chat preflight after the first HTTP400 (missing usage counted as $0.01). Total allocation $2.03; unallocated $2.97. No paid Jev replay: parse its retained responses offline.

## EXP-010 final ledger

203 paid attempts; reported model costs $0.052009824. One HTTP400 preflight has no cost field: its full $0.01 allowance stays reserved; reported-cost sum does not imply that request was free. All other receipt costs were below $0.01. Permanent conservative reservations total $2.03, leaving $2.97 unreserved from the $5 project authorization. This is conservative admission accounting, not a claim that $2.03 was billed. No unallocated funds were used.

The offline Jev replay creates synthetic runner reservations but incurred no new model charge and is excluded from this ledger. Final per-run counts, receipt hashes, reported costs and unknown-cost flags: `output/reports/classification/exp010_summary_reviewed.json`. Live provider failover may produce error responses; do not infer zero billing from missing usage.

## EXP-011 allocation (before execution)

User 2026-10-06: continue. Reserve $0.505 for label/evidence-only chat follow-up: one preflight 0.005 plus 100 pilot attempts0.005each. Existing permanent reservations2.03; maximum after this experiment2.535 of5.00; unallocated2.465. Same GPT-4.1-mini rates checked in EXP-010; request <=4096bytes, output <=600tokens, conservative bound about0.0026/request. No new Jev requests or paid enrichment. Do not reuse old run budget as new funds.

## EXP-011 final ledger

101 additional paid attempts, all with reported usage: preflight $0.0001872, pilot $0.0179552, total $0.0181424. Reserve $0.505 permanently; cumulative reservations $2.535, unreserved $2.465. Cumulative known reported charges $0.070152224 across 304 paid attempts; one earlier unknown-cost preflight still retains $0.01. No paid Jev or extra evidence retrieval. Current hashes/costs: `output/reports/classification/exp011_summary_reviewed.json`; initial reports preserved with the correction in `exp011_provenance.json`.

## EXP-013 allocation (before paid execution)

2026-10-07: user approved mandatory-probability implementation. Allocate up to $1.010 for two one-notice preflights and 100 notices per backend, with one attempt per notice and $0.005 permanent reservation per attempted request. Existing reservations $2.535; maximum cumulative $3.545, leaving $1.455 unreserved. Stop a backend if its preflight is invalid; no automatic retries or extra tuning. Same frozen sparse exposed packets for both models; no unverified matching candidates used.

Public pricing refreshed 2026-10-07: GPT-4.1-mini prompt $0.40/million, completion $1.60/million; Jev prompt $0.042/million and completion $0. Frozen JSON snapshots in data/raw/openrouter, hashes in source manifest. Request cap 5,000 bytes, chat output cap 1,600 tokens: conservative one-token-per-byte bound $0.00456, below $0.005. Jev's entire 32,000-token advertised context costs $0.001344, also below allowance. Dry run must confirm all requests fit before any send. No web-search tool is requested. The $1.010 is an admission reservation, not predicted billing.

## EXP-013 current execution ledger

102 paid attempts: Jev preflight +100pilot; chat preflight invalid and backend stopped. Reported additional $0.004234224; permanently reserved $0.510. Cumulative reported $0.074386448 plus the earlier unknown-cost preflight; cumulative reservations $3.045, unreserved $1.955. The unused $0.500 chat-pilot allocation incurred no attempt and no reservation. Synthetic offline replay is excluded. Detailed receipt/checkpoint/prediction hashes and costs: `output/reports/classification/exp013_summary.json`.

## EXP-015 allocation (before execution)

User 2026-10-07: continue accuracy/log-loss iteration. One fixed Jev definitions profile on the same 100 masked packets, no separate preflight or retry. Allocate $0.500 at $0.005/attempt; existing permanent reservations $3.045, maximum after the run $3.545, leaving $1.455 unreserved. Public pricing refreshed and matched the EXP-013 snapshot (SHA-256 `556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba`). Prompt $0.042/million, completion $0; full-context cost $0.001344 below the allowance. Inspect all requests below the 10,000-byte cap before sending. Offline sensitivity has no paid allocation.

## EXP-015 final execution ledger

100 additional paid attempts, all with reported usage: $0.004734996 reported; $0.500 permanently reserved. Cumulative 506 paid attempts, known reported cost $0.079121444 plus the earlier unknown-cost preflight retaining its $0.01 allowance. Cumulative reservations $3.545; $1.455 unreserved from the $5 authorization. No extra preflight, retry or model sweep. Offline sensitivity is excluded. Detailed receipt hashes and costs: `output/reports/classification/exp015_summary.json`.

## EXP-016 allocation before execution

Independent matching review passed with no blockers. Reserve $0.940 for94rich and94paired sparse Jev attempts, $.470perarm, $.005perattempt, oneattempt/no retries, no extra preflight. Existing reservations3.545; maximum4.485, leaving$.515 unreserved. Publicpricing refreshed2026-10-07 unchanged endpointSHA556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba; fullcontext$.001344 belowallowance. Dryruns94each max4204/2005bytes below24000cap; labelprofile unchanged, max1600tokens. Input/output/fingerprint details in EXP-016 note.

## EXP-016 final ledger

188additionalpaidattempts; all reportedusage. Additionalreported$0.009034788; cumulativeknown$0.088156232 across694paidattempts, plus earlierunknowncost. Permanentreservations$4.485, unreserved$.515. No retries/preflight/replacementrun. Receipt reconciliation follows in exp016_live_reviewed.json.

## EXP-017 allocation before execution

User2026-10-07: continue. Reserve$.500 for100rich Jev attempts at$.005 each, one attempt/no retries, no additional preflight. Existing permanent reservations$4.485; maximum$4.985, leaving$.015 unreserved. Public pricing unchanged;100dry-run packets max4356bytes below24000cap. Original$5budget remains binding; no reuse of prior allowances.

## EXP-017 final ledger

100additionalpaidattempts, allwithreportedusage:$.005923512. Cumulative794attempts, knownreported$.094079744 plus earlierunknowncost; permanentconservative reservations$4.985, $.015unreserved. No retry or additionalpreflight. Costs/hashes independentlychecked in exp017_reviewed.json. Reservations are conservative admission limits, not claimed charges.

## EXP-018 reconciliation and allocation (user, 2026-10-07)

User approves fullbenchmark after explanation that completed confirmed charges needreconciliation. Preservehistorical reservation ledger; finalize completedknownusage at reportedcost, retainfullcap forunknownbilling. Verified794paidattempts:known$.094079744 plus$.01unknownallowance, accounted$.104079744; available$4.895920256. Sourcehashes in exp018_budget_reconciliation.json. Allocate$1.728=1152one-shotJevattempts at$.0015/context-bound each. Maximumaccountedplusnewallocation$1.832079744, remaining$3.167920256 under original$5. No replaycounts, retries, extra preflight or freshbudget. Endpointpricing refreshedsamehash; fullcontext$.001344 belowcap. Finalreceiptcostsreplaceknowninflightcaps afterreview; unknownchargesremainfullyreserved.

## EXP-018 completed receipt ledger

1152 additional one-shot attempts, all completed with reported costs; reported $0.068066502, unknown allowance $0. New in-flight caps totaled $1.728 and are finalized at reported costs after review. Cumulative known reported $0.162146246; earlier unknown remains $0.01; cumulative accounted $0.172146246, remaining $4.827853754. Cumulative live attempts 1,946. No retries or extra calls. Source hashes in exp018_execution_summary.json.

## Project authorization raised to $10 (user, 2026-10-07)

User explicitly raises the cumulative total budget to $10 and authorizes production classification of the full warn-live dataset, infrastructure improvements, state reassessment and signal plots. Prior accounted spending remains $0.172146246 (known reported $0.162146246 plus unknown allowance $0.01); remaining $9.827853754. This is a $5 increase in the cumulative ceiling, not a new per-run budget. Production admission must reserve a conservative cap before every send, finalize confirmed costs, and retain unknown/ambiguous reservations. Allocation and exact pricing/input sizes follow infrastructure review. No subagent paid calls.

## EXP-019 registered production allocation

Cumulative ceiling USD10; prior accounted USD0.172146246. One project-wide registered campaign, local rolling allowance9.5, perattemptcap0.0015,8HTTPworkers. Reservation before send; known costs settle, unknown caps retained; no automatic resend. Exact1152benchmarkresponses verifiedreused atzero newcharge.100new-attempt canary passed atUSD0.005604060, independently matched133430prompttokens×USD0.000000042. Full88305source-notice campaign continues on the same frozen journal; final cost reconciliation follows completion. Registration prevents a second directory from allocating the same prior balance.

## EXP-019 provider funding block (independently reconciled)

63347newattempts:63329completed/18HTTP402creditdeclines;1152benchmarkreuses incurzero newcharge. KnownnewcostUSD3.600783900;18unknowncapsUSD0.027remainreserved. CumulativeknownUSD3.762930146 + unknownallowancesUSD0.037 =accountedUSD3.799930146;remainingUSD6.200069854 ofUSD10ceiling. No retriedrequests. Provideraccountbalanceapproximately -USD0.01140759 causedhalt; it isseparatefromtheproject'sspendingauthority. Report output/reports/classification/exp019_credit_halt_reviewed.json. Awaituserfundingconfirmation;verifyproviderbalancebeforeauditedreset/resume.

## Funding restored and bounded manual recovery

User added USD10provideraccountcredits; this is funding, not additional projectauthorization. Free balance check USD9.98859241 followed audited clearance; original campaign resumes pending rows. After completion, reserve additional18×USD0.0015=USD0.027for confirmed creditdeclines, keeping originalunknown USD0.027. Sequential manual recovery holds globalprojectlock, checks cumulativeaccounting+reservation≤USD10, stops onfirstfailed/modelmismatched reply, and produces new immutable lineage. Final costs follow receipt review.

## EXP-019 complete campaign including manual recovery

Mainproduction87153attempts:87134known-costvalid/19unknownfailures;1152priorresultsreusedatnonewcharge. MainknownUSD4.960459014 +retained19capsUSD0.0285=localUSD4.988959014. Manual19recoveryattempts allvalid/knowncostUSD0.001062306; oldcapsretained. AddpriorknownUSD0.162146246 andunknownUSD0.01: cumulativeknownUSD5.123667566 +unknownUSD0.0385=accountedUSD5.162167566;USD4.837832434remainingofUSD10.89018cumulativepaidattempts (1946prior+87153production+19manual). ProviderUSD10topupisaccountfundingonly. No furtherpaidcallsplannedforfactorplots. Immutablefinalreportoutput/reports/classification/exp019_complete_classification.json; independentreceiptverificationpending.

Independent final receipt review passed all campaign/recovery counts, costs, retained caps and remaining allowance. Evidence: output/reports/classification/exp019_independent_review.json. No further model calls are needed for these plots.

## EXP-034 refresh campaign (planned 2026-10-29)

Close the EXP-019 campaign (identity `2d96fbd6…728f`) at its independently reviewed cumulative total USD5.162167566 (`output/reports/classification/exp019_independent_review.json`), then register the EXP-034 campaign with prior USD5.162167566, local allocation USD1.00, per-call cap USD0.0015, eight workers, ceiling USD10 (DEC-028). Maximum cumulative after EXP-034: USD6.162167566. Expected cost about USD0.55–0.60 for 10,544 requests at the unchanged public prompt price (2026-10-29 check). Within the user's standing $10 authorization; no subagent calls.

## EXP-034 refresh campaign complete (2026-10-29)

EXP-019 closed in the ledger at USD5.162167566. EXP-034: 10,544 attempts, all completed with known cost, 0 unknown usage, no retries. Known cost USD0.564186714 (independently summed from receipts). Cumulative accounted USD5.72635428; remaining USD4.27364572 of USD10. Report `output/reports/classification/exp034_refresh_summary.json`.
