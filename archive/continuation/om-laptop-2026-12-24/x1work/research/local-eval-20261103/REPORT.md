# Local candidate evaluation — 3 November 2026
**Decision: retain x3mf as the incumbent comparator; investigate x3mf2 before promotion.** x3mf2 has the highest observed competition-pool score, but its extra advantage is seed-sensitive and does not establish a robust overall upgrade. Early banking deserves a cheaper, scenario-specific refinement. The current Vesper order and both tested combinations regress substantially.

## Scope and reproducibility
Completed **5,562 new full matches**, plus **516 verified reused x3mf matches**: **6,078 unique deterministic match identities**, 39 complete run capsules. One separate 20-round atlas probe is excluded. Both sides ran on every map. No execution faults occurred for either team; fuel exhaustion occurred in every line, so these are not zero-fuel-out gate passes.
Checkout: `build/z-plan-5070`, commit `e090ae3` (full hash in campaign manifest); cached upstream `6f462c4`. GitHub DNS failed, so upstream freshness could not be established. The supplied archive is the candidate authority. Historical handoff/job instructions were read as project context; no comms push, submission, branch reset, or release selection was performed.
Official native CAMBC 4.0.0 / engine 2.0.0; official WASI SDK 33, clang 22.1.0. All 6,078 games share engine hash `85aa7167b44db7cea97509f55e997750520e33d644e9f4f90d6128c50eba1d21`. Used 18 parallel matches on 20 logical CPUs / 30 GiB RAM; sampled available memory remained above 14 GiB. No runner failures, timeouts, duplicate match identities or incomplete schedules were observed. Build seeds change real binaries and behaviours, not engine random seeds.
All source/Wasm SHA-256 values, maps, commands, logs and frozen game capsules are preserved. See [REPRODUCE.md](REPRODUCE.md), [campaign manifest](campaign-manifest.json), [run summary CSV](run-summary.csv), and [paired analysis](paired-summary.json). The source archive's reported hashes differ from these native Linux builds; conclusions apply to the recorded native builds, not untested platform binaries. All three feature-off ablations reproduce native v92 byte-for-byte. The combination control reproduces x3mf2 byte-for-byte.

## Sources and builds
| Name | Frozen source / configuration | Native Wasm SHA-256 prefix |
|---|---|---|
| v92 | `bots/eval1103_v92/src`; attached v92; NOVA_SEED=1 | `bf3f65d009c0` |
| earlybank_v99 | `bots/eval1103_earlybank_v99/src`; attached; X1_PORTFOLIO=1, X1_PORTFOLIO_FORCE=4; 0.6× carry until round 400 | `f20261eebd27` |
| x3mf2 | `bots/eval1103_x3mf2/src`; attached; X1_MAPFIT=1; 25 table rows, seed 1 | `10845056c183` |
| v92vesper | `bots/eval1103_v92vesper/src`; attached; X1_DRAFT_WIN=1, portfolio/mapfit off | `140ae139da53` |
| x3mf | `bots/eval1103_x3mf/src`; checkout x3 + X1_MAPFIT=1; 13 table rows | `8df6f3fe1c40` |
| v86h | `bots/v86h/src`; checkout historical baseline, default settings | `90f8527bdea7` |
| x1bru | `bots/x1bru/src`; checkout bruiser/item baseline, default settings | `7081e318426c` |
| v92_s2 | `bots/eval1103_v92_s2/src`; same named base; NOVA_SEED=2 | `5d09fd0d8b32` |
| earlybank_v99_s2 | `bots/eval1103_earlybank_v99_s2/src`; same named base; NOVA_SEED=2 | `d2d7fb81a86e` |
| x3mf2_s2 | `bots/eval1103_x3mf2_s2/src`; same named base; NOVA_SEED=2 | `43b1fbe200fd` |
| v92vesper_s2 | `bots/eval1103_v92vesper_s2/src`; same named base; NOVA_SEED=2 | `afd00bdf9889` |
| bank_off | `bots/eval1103_bank_off/src`; bank ablation: portfolio off; build only | `bf3f65d009c0` |
| vesper_off | `bots/eval1103_vesper_off/src`; draft ablation: X1_DRAFT_WIN=0; build only | `bf3f65d009c0` |
| mf2_off | `bots/eval1103_mf2_off/src`; table ablation: X1_MAPFIT=0; build only | `bf3f65d009c0` |
| atlas | `bots/eval1103_atlas/src`; instrumentation only; X1_ATLAS=2, one excluded 20-round probe | `63b76e083b37` |
| bankvesper | `bots/eval1103_bankvesper/src`; build only; never simulated | `7a6b1a8d5351` |
| mf2bank | `bots/eval1103_mf2bank/src`; attached earlybank + x3mf2 table, X1_MAPFIT=1 | `ba5e2978d4c2` |
| mf2vesper | `bots/eval1103_mf2vesper/src`; attached Vesper + x3mf2 table, X1_MAPFIT=1 | `29418be2fecf` |
| mf2control | `bots/eval1103_mf2control/src`; mapfit-only combination control; build only | `10845056c183` |
| x3mf_s2 | `bots/eval1103_x3mf_s2/src`; same named base; NOVA_SEED=2 | `93020a3f1336` |
| v86h_s2 | `bots/eval1103_v86h_s2/src`; same named base; NOVA_SEED=2 | `e0694548b346` |
Full hashes and every source-file hash are in the four `*build-manifest.json` files. `source-bundles.zip` freezes all evaluation/baseline source and SDK support files. Original candidate bundles remain in `candidates_20261103.zip`. No submitted source was edited.

## Executed schedules
| Panel | Schedule | New games | Reused games |
|---|---|---:|---:|
| A | 3 attached challengers × v92 × 86 maps × 2 sides | 516 | 0 |
| B | 4 attached bots × v86h/x1bru, plus 3 challengers × x3mf; 86 maps × 2 sides | 1892 | 0 |
| x3mf controls | x3mf × v92/v86h/x1bru; 86 maps × 2 sides | 0 | 516 |
| Generalisation | 5 seed-1 lines × v86h × (50 styled + 59 maze maps) × 2 sides | 1090 | 0 |
| Own seed 2 | v92/earlybank/x3mf2/Vesper/x3mf seed-2 builds × v86h; full pool | 860 | 0 |
| Opponent seed 2 | v92/x3mf/x3mf2 seed 1 × v86h seed 2; full pool | 516 | 0 |
| Combinations | mf2bank and mf2vesper × v86h/x1bru; full pool | 688 | 0 |
Styled/maze map hashes do not overlap the pool. The 70 local benchmark maps are exact pool duplicates and were not rerun. Generated maps are unseen relative to this campaign, not certified absent from all historical development. Native DZ-specific scripted duel assertions target a different architecture and were not used as strength evidence. All archived result integrity checks passed; see `logs/verify-final.log` and `logs/verify-reused.log`.

## Ranked primary comparison
Identical 344-game panel: full pool, both sides, v86h and x1bru, own seed 1. Margin = submitted gems minus opponent submitted gems. Conversion = aggregate banked / collected; it does not measure all possible pickup/loss pathways. Ranking 1–2 is tentative.
| Rank | Bot | Wins | Mean / median margin | Banked | Conversion | Deaths / kills | R250 / R500 banked | Fuel-outs |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | x3mf2 | 254/344 (73.8%) | +199.5 / +223.5 | 866.4 | 75.6% | 9.86 / 9.81 | 85.7 / 244.6 | 360 |
| 2 | x3mf | 245/344 (71.2%) | +181.7 / +211.0 | 857.5 | 75.5% | 9.92 / 9.70 | 84.1 / 243.6 | 377 |
| 3 | v92 | 225/344 (65.4%) | +124.2 / +164.5 | 832.5 | 74.7% | 10.53 / 9.12 | 84.8 / 241.0 | 370 |
| 4 | earlybank_v99 | 194/344 (56.4%) | +10.2 / +78.0 | 776.6 | 68.9% | 12.00 / 9.02 | 83.6 / 219.5 | 530 |
| 5 | v92vesper | 168/344 (48.8%) | -47.3 / -36.5 | 734.7 | 74.9% | 10.52 / 7.83 | 76.6 / 212.4 | 283 |
R250/R500 values use only matches reaching the requested round, without treating early endings as zero; exact denominators and collected/death/gold values are in `panel-summary.json`. Faults are zero throughout. Fuel-outs are event counts, not game counts. Full mean/p99 ordinary-turn fuel, affected-game counts, gold, collection, gem loss and round lengths appear in `run-summary.csv` and `enriched-games.json`. Champion kills use native summaries; replay contact/survival uses round-sampled proxies.

## Paired evidence and uncertainty
| Comparison, external panel | Gained / lost wins | Net | Δ win rate, 95% map interval | Δ mean margin, 95% map interval |
|---|---:|---:|---:|---:|
| x3mf2 vs v92 | 41 / 12 | +29 | +8.43 pp [+4.36, +12.79] | +75.3 [+33.4, +125.3] |
| x3mf2 vs x3mf | 16 / 7 | +9 | +2.62 pp [-0.29, +5.81] | +17.8 [-3.0, +38.9] |
| earlybank_v99 vs v92 | 53 / 84 | -31 | -9.01 pp [-15.12, -2.91] | -114.0 [-180.1, -48.3] |
| v92vesper vs v92 | 29 / 86 | -57 | -16.57 pp [-22.97, -10.17] | -171.5 [-234.7, -111.6] |
Against v92 directly: earlybank 81/172, x3mf2 105/172, Vesper 72/172; x3mf control 96/172. Against x3mf directly: earlybank 86/172, x3mf2 95/172, Vesper 65/172. The x3mf2-v92 direct screen is vulnerable to selection bias because local v92 results informed the fitting.
Bootstrap: 12,000 whole-map resamples, keeping both sides and all common opponents together; fixed RNG 1103. These exploratory 95% percentile intervals are not adjusted for multiple comparisons. Deterministic cells are not independent trials, and seeds reuse the same maps. Fixed-pool scores are exact observations; map intervals quantify map-mixture sensitivity. Opponents are strategically different versions of our own family, not independent elite ladder teams.

## x3mf2 overfitting audit
**There is substantive seed-specific overfitting risk; broad strength is unproven.** The new 12 fitted maps account for all primary improvement: +12 net wins / 48 external games and +171.7 margin/game. The old 13 fitted maps are unchanged; the 61 other maps lose 3 wins / 244 and 8.7 margin/game. This is a specialised lookup table, so lack of gain where its fingerprints do not match is expected and is not itself proof of overfitting.
| Robustness environment | x3mf wins | x3mf2 wins | Net | Δ mean margin |
|---|---:|---:|---:|---:|
| Own seed 1, v86h seed 1 | 115/172 | 122/172 | +7 | +21.2 |
| Own seed 2, v86h seed 1 | 92/172 | 90/172 | -2 | -21.1 |
| Own seed 1, v86h seed 2 | 107/172 | 108/172 | +1 | -4.2 |
| Own seed 1, x1bru | 130/172 | 132/172 | +2 | +14.4 |
On the **new 12 fitted maps**, own seed 2 reverses the margin gain to **−97.9/game** (−1 net win / 24); changing only the opponent seed leaves **+8.8/game** (+1 / 24). Small denominators give wide intervals, but this is far less robust than the original +171.7. Across the four equally weighted robustness environments (688 paired cells, 86 map clusters), x3mf2 has **27 gained / 19 lost wins: +1.16 pp [−1.16, +3.63]**, and **+2.6 margin [−18.7, +21.4]**. This does not establish an upgrade over x3mf.
Generated-map results versus v86h: x3mf2 **111/218**, x3mf **111/218**, v92 **110/218**. An atlas probe verified that changed styled map `gen4_0145` has fingerprint `100,85,16,280`, which matches no x3mf2 table row. Thus at least some outcome changes arise from fuel/code-layout effects rather than a fitted strategy activating. Do not credit those as table generalisation. The supplied README also reports weak ladder transfer; that is unverified historical context and is not added to our game counts.
Recommendation: **investigate/refine, not promote**. Refit using multiple own and opponent seeds and leave-one-opponent-out validation on each targeted map; freeze the table before a new validation campaign. Prefer a smaller stable subset of rows if their effects survive those controls. Repeatedly tuning on these validation cells would invalidate them as future holdouts. See [OVERFITTING.md](OVERFITTING.md) and [stratified evidence](overfit-analysis.json).

## Scenarios, mechanisms and reliability
| Bot | Styled /100 | Maze /118 | Own seed 2 vs v86h /172 |
|---|---:|---:|---:|
| v92 | 50 | 60 | 86 |
| x3mf | 50 | 61 | 92 |
| x3mf2 | 51 | 60 | 90 |
| earlybank_v99 | 53 | 66 | 74 |
| v92vesper | 40 | 45 | 78 |
Earlybank is the best observed generated-map line, 119/218, but its +3 styled and +6 maze wins over v92 have intervals including zero. Styled margin actually falls 36.8/game; maze margin rises 54.1 with interval [−28.6,+142.5]. It is a refinement lead, not a proven generalisation win. In the external pool panel, x3mf2 side A/B records are 124/172 and 130/172; x3mf is 124 and 121. C1 favours x3mf (51/72 vs 50); x3mf2 improves C3/C4/C5 (71/96, 39/52, 66/84). Vesper leads tiny C2 at 13/16 versus 12/16; that is too small for a scenario-specific recommendation. Categories were recovered from the production portfolio stdout and its shipped classifier; the referenced atlas JSON was absent from this checkout.
Earlybank activation was observed in all 172 screen games: profile 4 selected, with map-analysis costs up to **74,238 fuel per body**. Its external panel adds **164 early-round fuel-outs** versus v92 (272 vs 108); round-3 events rise from 22 to 144. Despite the smaller intended bags, mean first bank moves **175.1→194.4 rounds**, pre-400 submissions **7.03→6.85/game**, bank size **45.6→43.7**, and conversion **75.0%→69.4%**. Deaths increase 1.47/game. This suggests startup overhead and changed trajectories undermine the intended mechanism; it is not an inactive feature. A cheaper selection path and narrower scope merit a separate controlled test.
Vesper is drafted in 132/172 screen games versus the baseline’s 24/172, so the feature activates. In the external panel, kills fall 9.12→7.83/game, banked gems 832.5→734.7, while deaths remain about 10.5; the failure is not simply more deaths or fuel. Reduced economic throughput and matchup/roster fit deserve attention. The current unconditional order should not be selected.

## Replay evidence and combinations
Decoded 16 selected full replays with the pinned official engine reader and existing `fight_review.mjs`; raw payloads, audit JSON and a compact summary are in `replay-audits/` and `replay-audit-summary.json`. These are explanatory examples selected after observing outcomes, not an unbiased causal sample.
- `00ribs`: x3mf2 side A banked delta −492, sampled deaths 15→27; side B banked delta +871, deaths 37→16. Side A has 17 lone deaths; do not hide the regression behind the side-B win.
- `01gold-rush`: x3mf2 side B banked delta +899; sampled deaths 31→7 and dead champion-rounds 1,869→425. Side A banked delta −157 despite deaths 8→2: survival alone does not guarantee score.
- `00vault-B`: earlybank banked delta −1,203 versus x3mf, with 436 carried gems at sampled deaths versus zero. Smaller nominal bags did not make this trajectory safe. `01starfish-A` is the counterexample: +918 banked, deaths 34→9, carried gems at death 188→8.
- `03showdown`: Vesper banked deltas −895 on A and +942 on B. Its side-A audit shows 492 gems carried at deaths; the draft is highly matchup/side sensitive.
Controlled combinations used x3mf2’s table with the attached banking or draft change. Disabling the partner feature reproduced x3mf2’s exact binary. **mf2bank: 196/344**, 500 fuel-outs, −58 net wins / −159.5 margin versus x3mf2; **mf2vesper: 182/344**, 297 fuel-outs, −72 / −198.6. Both regress with clustered intervals excluding zero. Reject these current combinations; do not assume positive components stack. The unused bank+Vesper build was never simulated or counted as evidence.

Worst x3mf2 pool maps across the paired external panel (four games per map): `00the-line` (-467 mean margin, 1/4 wins), `00crater` (-331 mean margin, 1/4 wins), `00happy-halloween` (-280 mean margin, 1/4 wins), `00stampede` (-205 mean margin, 2/4 wins), `00corners` (-204 mean margin, 1/4 wins). Full per-line lists are in `worst-maps.json`.

## Final recommendations
1. **x3mf2 — investigate/refine.** Highest observed seed-1 pool score, but no defensible robust promotion over x3mf after seed transfer checks.
2. **x3mf — retain as comparator/incumbent.** Tied on generated maps and ahead in the own-seed-2 control; also has fuel exhaustion to address.
3. **v92 — retain reference.** Stable source baseline; weaker pool scores than both map-fit lines.
4. **Early banking — refine.** Generated-map signal merits cheaper startup and conditional deployment research, not global adoption.
5. **Vesper order — reject current unconditional configuration.** Reconsider only with roster/map/matchup conditions and improved economic evidence.
No ladder submission, candidate merge, protected-branch change, or selected-release replacement occurred. Local scores cannot establish a ladder winner, especially with same-family opponents, finite tuned maps, different platform build hashes and shared historical development.
