# Native exploration adapter review

Reviewed R1 commit 3bdd3ae240811ba38ed4679fcb6a4ffbb99749b6. The sampler explicitly aggregates physical group aliases, including fallback and teacher mass, and charges the sampling outside debug_block. These are useful foundations.

Not training-ready: execution checks, monotonic decision counters, native collector, debug/release parity and trainable head were explicitly still missing in R1's report.

Source finding: CNA1 emits candidate probabilities with %.9f. Tiny positive probabilities can round to zero, so successful replay on one game does not validate all probabilities. Use round-trip precision or exact binary values; record exact epsilon/gate and reject nonfinite/invalid distributions rather than silently changing the policy.

Source finding: nn_lf[500] is logged but does not in itself reconstruct the path-dependent Q16/asynchronous backbone. The future head must consume and log actual frozen runtime inputs/latents. Replay from already-logged candidate probabilities verifies aggregation, not head inference from observations.

The reported 1020-425 win with 36 fuel-outs was an exploration-only single game, not learned improvement. No independent raw PC episode replay was performed in this review.

Priority remains one complete native-head episode, then one bounded training batch and matched exploration-only comparison. Findings delivered in issue5 JOHNDOE message54.
