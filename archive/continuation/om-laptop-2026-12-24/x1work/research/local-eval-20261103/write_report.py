import json,pathlib,statistics as st,collections,zipfile,hashlib
R=pathlib.Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103'
load=lambda n:json.loads((D/n).read_text())
S=load('panel-summary.json');P=load('paired-summary.json');G=load('enriched-games.json');O=load('overfit-analysis.json');rob=load('robustness-panel.json')
lines=[]
def put(s=''):lines.append(s)
put('# Local candidate evaluation — 3 November 2026')
put('**Decision: retain x3mf as the incumbent comparator; investigate x3mf2 before promotion.** x3mf2 has the highest observed competition-pool score, but its extra advantage is seed-sensitive and does not establish a robust overall upgrade. Early banking deserves a cheaper, scenario-specific refinement. The current Vesper order and both tested combinations regress substantially.')
put('\n## Scope and reproducibility')
put('Completed **5,562 new full matches**, plus **516 verified reused x3mf matches**: **6,078 unique deterministic match identities**, 39 complete run capsules. One separate 20-round atlas probe is excluded. Both sides ran on every map. No execution faults occurred for either team; fuel exhaustion occurred in every line, so these are not zero-fuel-out gate passes.')
put('Checkout: `build/z-plan-5070`, commit `e090ae3` (full hash in campaign manifest); cached upstream `6f462c4`. GitHub DNS failed, so upstream freshness could not be established. The supplied archive is the candidate authority. Historical handoff/job instructions were read as project context; no comms push, submission, branch reset, or release selection was performed.')
put('Official native CAMBC 4.0.0 / engine 2.0.0; official WASI SDK 33, clang 22.1.0. All 6,078 games share engine hash `85aa7167b44db7cea97509f55e997750520e33d644e9f4f90d6128c50eba1d21`. Used 18 parallel matches on 20 logical CPUs / 30 GiB RAM; sampled available memory remained above 14 GiB. No runner failures, timeouts, duplicate match identities or incomplete schedules were observed. Build seeds change real binaries and behaviours, not engine random seeds.')
put('All source/Wasm SHA-256 values, maps, commands, logs and frozen game capsules are preserved. See [REPRODUCE.md](REPRODUCE.md), [campaign manifest](campaign-manifest.json), [run summary CSV](run-summary.csv), and [paired analysis](paired-summary.json). The source archive\'s reported hashes differ from these native Linux builds; conclusions apply to the recorded native builds, not untested platform binaries. All three feature-off ablations reproduce native v92 byte-for-byte. The combination control reproduces x3mf2 byte-for-byte.')
put('\n## Sources and builds')
put('| Name | Frozen source / configuration | Native Wasm SHA-256 prefix |')
put('|---|---|---|')
manifest=load('build-manifest.json')['builds']+load('extra-build-manifest.json')+load('combo-build-manifest.json')+load('seed-control-build-manifest.json')
configs={'v92':'attached v92; NOVA_SEED=1','earlybank_v99':'attached; X1_PORTFOLIO=1, X1_PORTFOLIO_FORCE=4; 0.6× carry until round 400','x3mf2':'attached; X1_MAPFIT=1; 25 table rows, seed 1','v92vesper':'attached; X1_DRAFT_WIN=1, portfolio/mapfit off','x3mf':'checkout x3 + X1_MAPFIT=1; 13 table rows','mf2bank':'attached earlybank + x3mf2 table, X1_MAPFIT=1','mf2vesper':'attached Vesper + x3mf2 table, X1_MAPFIT=1','v86h':'checkout historical baseline, default settings','x1bru':'checkout bruiser/item baseline, default settings','bankvesper':'build only; never simulated','atlas':'instrumentation only; X1_ATLAS=2, one excluded 20-round probe','bank_off':'bank ablation: portfolio off; build only','vesper_off':'draft ablation: X1_DRAFT_WIN=0; build only','mf2_off':'table ablation: X1_MAPFIT=0; build only','mf2control':'mapfit-only combination control; build only'}
for row in manifest:
 name=row['bot'].removeprefix('eval1103_');conf=configs.get(name,'same named base; NOVA_SEED=2')
 put(f"| {name} | `bots/{row['bot']}/src`; {conf} | `{row['wasm_sha256'][:12]}` |")
put('Full hashes and every source-file hash are in the four `*build-manifest.json` files. `source-bundles.zip` freezes all evaluation/baseline source and SDK support files. Original candidate bundles remain in `candidates_20261103.zip`. No submitted source was edited.')
put('\n## Executed schedules')
put('| Panel | Schedule | New games | Reused games |')
put('|---|---|---:|---:|')
for row in [('A','3 attached challengers × v92 × 86 maps × 2 sides',516,0),('B','4 attached bots × v86h/x1bru, plus 3 challengers × x3mf; 86 maps × 2 sides',1892,0),('x3mf controls','x3mf × v92/v86h/x1bru; 86 maps × 2 sides',0,516),('Generalisation','5 seed-1 lines × v86h × (50 styled + 59 maze maps) × 2 sides',1090,0),('Own seed 2','v92/earlybank/x3mf2/Vesper/x3mf seed-2 builds × v86h; full pool',860,0),('Opponent seed 2','v92/x3mf/x3mf2 seed 1 × v86h seed 2; full pool',516,0),('Combinations','mf2bank and mf2vesper × v86h/x1bru; full pool',688,0)]:put(f'| {row[0]} | {row[1]} | {row[2]} | {row[3]} |')
put('Styled/maze map hashes do not overlap the pool. The 70 local benchmark maps are exact pool duplicates and were not rerun. Generated maps are unseen relative to this campaign, not certified absent from all historical development. Native DZ-specific scripted duel assertions target a different architecture and were not used as strength evidence. All archived result integrity checks passed; see `logs/verify-final.log` and `logs/verify-reused.log`.')
put('\n## Ranked primary comparison')
put('Identical 344-game panel: full pool, both sides, v86h and x1bru, own seed 1. Margin = submitted gems minus opponent submitted gems. Conversion = aggregate banked / collected; it does not measure all possible pickup/loss pathways. Ranking 1–2 is tentative.')
put('| Rank | Bot | Wins | Mean / median margin | Banked | Conversion | Deaths / kills | R250 / R500 banked | Fuel-outs |')
put('|---:|---|---:|---:|---:|---:|---:|---:|---:|')
for i,b in enumerate(['x3mf2','x3mf','v92','earlybank_v99','v92vesper'],1):
 s=S['external'][b];put(f"| {i} | {b} | {s['wins']}/344 ({s['winrate']:.1%}) | {s['mean_margin']:+.1f} / {s['median_margin']:+.1f} | {s['banked']:.1f} | {s['conversion']:.1%} | {s['deaths']:.2f} / {s['kills']:.2f} | {s['R250_banked']:.1f} / {s['R500_banked']:.1f} | {s['fuel_outs']} |")
put('R250/R500 values use only matches reaching the requested round, without treating early endings as zero; exact denominators and collected/death/gold values are in `panel-summary.json`. Faults are zero throughout. Fuel-outs are event counts, not game counts. Full mean/p99 ordinary-turn fuel, affected-game counts, gold, collection, gem loss and round lengths appear in `run-summary.csv` and `enriched-games.json`. Champion kills use native summaries; replay contact/survival uses round-sampled proxies.')
put('\n## Paired evidence and uncertainty')
put('| Comparison, external panel | Gained / lost wins | Net | Δ win rate, 95% map interval | Δ mean margin, 95% map interval |')
put('|---|---:|---:|---:|---:|')
for a,b in [('v92','x3mf2'),('x3mf','x3mf2'),('v92','earlybank_v99'),('v92','v92vesper')]:
 p=P[f'external:{a}->{b}'];ci=p['winrate_delta_map_CI'];mi=p['margin_delta_map_CI'];put(f"| {b} vs {a} | {p['gained']} / {p['lost']} | {p['net_wins']:+d} | {100*p['winrate_delta']:+.2f} pp [{100*ci[0]:+.2f}, {100*ci[1]:+.2f}] | {p['margin_delta']:+.1f} [{mi[0]:+.1f}, {mi[1]:+.1f}] |")
put('Against v92 directly: earlybank 81/172, x3mf2 105/172, Vesper 72/172; x3mf control 96/172. Against x3mf directly: earlybank 86/172, x3mf2 95/172, Vesper 65/172. The x3mf2-v92 direct screen is vulnerable to selection bias because local v92 results informed the fitting.')
put('Bootstrap: 12,000 whole-map resamples, keeping both sides and all common opponents together; fixed RNG 1103. These exploratory 95% percentile intervals are not adjusted for multiple comparisons. Deterministic cells are not independent trials, and seeds reuse the same maps. Fixed-pool scores are exact observations; map intervals quantify map-mixture sensitivity. Opponents are strategically different versions of our own family, not independent elite ladder teams.')
put('\n## x3mf2 overfitting audit')
put('**There is substantive seed-specific overfitting risk; broad strength is unproven.** The new 12 fitted maps account for all primary improvement: +12 net wins / 48 external games and +171.7 margin/game. The old 13 fitted maps are unchanged; the 61 other maps lose 3 wins / 244 and 8.7 margin/game. This is a specialised lookup table, so lack of gain where its fingerprints do not match is expected and is not itself proof of overfitting.')
put('| Robustness environment | x3mf wins | x3mf2 wins | Net | Δ mean margin |')
put('|---|---:|---:|---:|---:|')
for a,b,opp,label in [('x3mf','x3mf2','v86h','Own seed 1, v86h seed 1'),('x3mf_s2','x3mf2_s2','v86h','Own seed 2, v86h seed 1'),('x3mf','x3mf2','v86h_s2','Own seed 1, v86h seed 2'),('x3mf','x3mf2','x1bru','Own seed 1, x1bru')]:
 aa=[g for g in G if g['bot']==a and g['opponent']==opp and g['set']=='pool'];bb=[g for g in G if g['bot']==b and g['opponent']==opp and g['set']=='pool'];put(f"| {label} | {sum(g['outcome']=='team'+g['side'] for g in aa)}/172 | {sum(g['outcome']=='team'+g['side'] for g in bb)}/172 | {sum(g['outcome']=='team'+g['side'] for g in bb)-sum(g['outcome']=='team'+g['side'] for g in aa):+d} | {st.mean(g['banked']-g['opponent_banked'] for g in bb)-st.mean(g['banked']-g['opponent_banked'] for g in aa):+.1f} |")
put('On the **new 12 fitted maps**, own seed 2 reverses the margin gain to **−97.9/game** (−1 net win / 24); changing only the opponent seed leaves **+8.8/game** (+1 / 24). Small denominators give wide intervals, but this is far less robust than the original +171.7. Across the four equally weighted robustness environments (688 paired cells, 86 map clusters), x3mf2 has **27 gained / 19 lost wins: +1.16 pp [−1.16, +3.63]**, and **+2.6 margin [−18.7, +21.4]**. This does not establish an upgrade over x3mf.')
put('Generated-map results versus v86h: x3mf2 **111/218**, x3mf **111/218**, v92 **110/218**. An atlas probe verified that changed styled map `gen4_0145` has fingerprint `100,85,16,280`, which matches no x3mf2 table row. Thus at least some outcome changes arise from fuel/code-layout effects rather than a fitted strategy activating. Do not credit those as table generalisation. The supplied README also reports weak ladder transfer; that is unverified historical context and is not added to our game counts.')
put('Recommendation: **investigate/refine, not promote**. Refit using multiple own and opponent seeds and leave-one-opponent-out validation on each targeted map; freeze the table before a new validation campaign. Prefer a smaller stable subset of rows if their effects survive those controls. Repeatedly tuning on these validation cells would invalidate them as future holdouts. See [OVERFITTING.md](OVERFITTING.md) and [stratified evidence](overfit-analysis.json).')
put('\n## Scenarios, mechanisms and reliability')
put('| Bot | Styled /100 | Maze /118 | Own seed 2 vs v86h /172 |')
put('|---|---:|---:|---:|')
for b in ['v92','x3mf','x3mf2','earlybank_v99','v92vesper']:put(f"| {b} | {S['styled'][b]['wins']} | {S['maze'][b]['wins']} | {S['external'][b+'_s2']['wins']} |")
put('Earlybank is the best observed generated-map line, 119/218, but its +3 styled and +6 maze wins over v92 have intervals including zero. Styled margin actually falls 36.8/game; maze margin rises 54.1 with interval [−28.6,+142.5]. It is a refinement lead, not a proven generalisation win. In the external pool panel, x3mf2 side A/B records are 124/172 and 130/172; x3mf is 124 and 121. C1 favours x3mf (51/72 vs 50); x3mf2 improves C3/C4/C5 (71/96, 39/52, 66/84). Vesper leads tiny C2 at 13/16 versus 12/16; that is too small for a scenario-specific recommendation. Categories were recovered from the production portfolio stdout and its shipped classifier; the referenced atlas JSON was absent from this checkout.')
put('Earlybank activation was observed in all 172 screen games: profile 4 selected, with map-analysis costs up to **74,238 fuel per body**. Its external panel adds **164 early-round fuel-outs** versus v92 (272 vs 108); round-3 events rise from 22 to 144. Despite the smaller intended bags, mean first bank moves **175.1→194.4 rounds**, pre-400 submissions **7.03→6.85/game**, bank size **45.6→43.7**, and conversion **75.0%→69.4%**. Deaths increase 1.47/game. This suggests startup overhead and changed trajectories undermine the intended mechanism; it is not an inactive feature. A cheaper selection path and narrower scope merit a separate controlled test.')
put('Vesper is drafted in 132/172 screen games versus the baseline’s 24/172, so the feature activates. In the external panel, kills fall 9.12→7.83/game, banked gems 832.5→734.7, while deaths remain about 10.5; the failure is not simply more deaths or fuel. Reduced economic throughput and matchup/roster fit deserve attention. The current unconditional order should not be selected.')
put('\n## Replay evidence and combinations')
put('Decoded 16 selected full replays with the pinned official engine reader and existing `fight_review.mjs`; raw payloads, audit JSON and a compact summary are in `replay-audits/` and `replay-audit-summary.json`. These are explanatory examples selected after observing outcomes, not an unbiased causal sample.')
put('- `00ribs`: x3mf2 side A banked delta −492, sampled deaths 15→27; side B banked delta +871, deaths 37→16. Side A has 17 lone deaths; do not hide the regression behind the side-B win.')
put('- `01gold-rush`: x3mf2 side B banked delta +899; sampled deaths 31→7 and dead champion-rounds 1,869→425. Side A banked delta −157 despite deaths 8→2: survival alone does not guarantee score.')
put('- `00vault-B`: earlybank banked delta −1,203 versus x3mf, with 436 carried gems at sampled deaths versus zero. Smaller nominal bags did not make this trajectory safe. `01starfish-A` is the counterexample: +918 banked, deaths 34→9, carried gems at death 188→8.')
put('- `03showdown`: Vesper banked deltas −895 on A and +942 on B. Its side-A audit shows 492 gems carried at deaths; the draft is highly matchup/side sensitive.')
put('Controlled combinations used x3mf2’s table with the attached banking or draft change. Disabling the partner feature reproduced x3mf2’s exact binary. **mf2bank: 196/344**, 500 fuel-outs, −58 net wins / −159.5 margin versus x3mf2; **mf2vesper: 182/344**, 297 fuel-outs, −72 / −198.6. Both regress with clustered intervals excluding zero. Reject these current combinations; do not assume positive components stack. The unused bank+Vesper build was never simulated or counted as evidence.')
put('\n## Final recommendations')
put('1. **x3mf2 — investigate/refine.** Highest observed seed-1 pool score, but no defensible robust promotion over x3mf after seed transfer checks.')
put('2. **x3mf — retain as comparator/incumbent.** Tied on generated maps and ahead in the own-seed-2 control; also has fuel exhaustion to address.')
put('3. **v92 — retain reference.** Stable source baseline; weaker pool scores than both map-fit lines.')
put('4. **Early banking — refine.** Generated-map signal merits cheaper startup and conditional deployment research, not global adoption.')
put('5. **Vesper order — reject current unconditional configuration.** Reconsider only with roster/map/matchup conditions and improved economic evidence.')
put('No ladder submission, candidate merge, protected-branch change, or selected-release replacement occurred. Local scores cannot establish a ladder winner, especially with same-family opponents, finite tuned maps, different platform build hashes and shared historical development.')
(D/'REPORT.md').write_text('\n'.join(lines)+'\n')
# Standalone focused answer to the user's follow-up.
(D/'OVERFITTING.md').write_text('''# x3mf2: overfitting check

**The concern is supported: x3mf2 is a specialised, seed-sensitive local improvement, not a demonstrated robust upgrade. Keep x3mf as the incumbent comparator.**

Against the two external local opponents, seed 1, x3mf2 wins 254/344 vs x3mf 245/344. The paired gain is +2.62 percentage points; the whole-map 95% interval is [−0.29,+5.81]. Mean margin gain is +17.8 gems [−3.0,+38.9].

The 12 newly fitted maps provide +12 net wins /48 and +171.7 margin/game; the 13 older fitted maps are unchanged. The other 61 maps lose 3 wins /244 and 8.7 margin/game. This is deliberate map-specific fitting, which is not inherently wrong for a fixed pool. Failure to improve maps where the table does not activate is not itself an overfitting test.

The meaningful transfer controls are less encouraging:

| Same 86-map pool, both sides | x3mf | x3mf2 | Net wins | Margin delta |
|---|---:|---:|---:|---:|
| Own seed 1, v86h seed 1 | 115/172 | 122/172 | +7 | +21.2 |
| Own seed 2, v86h seed 1 | 92/172 | 90/172 | −2 | −21.1 |
| Own seed 1, v86h seed 2 | 107/172 | 108/172 | +1 | −4.2 |
| Own seed 1, x1bru | 130/172 | 132/172 | +2 | +14.4 |

On the new 12 fitted maps specifically, the margin changes from +171.7/game in the original external panel to **−97.9** with own seed 2 and **+8.8** against the opponent's seed-2 build. These small map subsets have wide intervals; the concern is fragile transfer, not a claim that the table is certainly harmful.

Across those four equally weighted environments, resampling whole maps while retaining sides and environments, the gain is **+8 wins /688 (+1.16 pp; 95% interval [−1.16,+3.63])** and **+2.6 gems/game [−18.7,+21.4]**. There are 86 map clusters, not 688 independent trials.

On 50 styled and 59 maze maps against v86h, x3mf2 and x3mf both win **111/218**. Most behaviour is unchanged; the atlas probe confirms the changed styled map `gen4_0145` matches no x3mf2 row. Code/fuel differences can change a deterministic game even when the lookup feature is inactive. These should not be credited as strategy generalisation.

**Recommendation: investigate/refine; do not promote on the 105/172 v92 head-to-head result.** Refit and select rows against multiple own seeds and opponent builds, use leave-one-opponent-out validation on the fitted maps, then freeze the table before evaluating genuinely unused validation cells. Current validation cells become development data if used for tuning. Our own historical opponents cannot establish transfer to elite ladder teams; the supplied README's weak ladder transfer is historical context, not newly verified evidence.

All results: [full report](REPORT.md), [stratified paired evidence](overfit-analysis.json), [robustness panel](robustness-panel.json), [reproduction instructions](REPRODUCE.md).
''')
# Freeze source required for reproducing candidates and opponents; no build caches.
with zipfile.ZipFile(D/'source-bundles.zip','w',zipfile.ZIP_DEFLATED) as z:
 for bot in sorted({row['bot'] for row in manifest}):
  for p in sorted((R/'bots'/bot/'src').rglob('*')):
   if p.is_file():z.write(p,p.relative_to(R))
 for folder in ['sdk','cmake']:
  for p in sorted((R/folder).rglob('*')):
   if p.is_file():z.write(p,p.relative_to(R))
 z.write(R/'cambc.toml','cambc.toml')
checks=dict(games=len(G),new_games=sum(g['run'].startswith('ce1103-') for g in G),reused_games=sum(not g['run'].startswith('ce1103-') for g in G),runs=len(set(g['run'] for g in G)),faults=sum(g['faults'] for g in G),opponent_faults=sum(g['opponent_faults'] for g in G),engine_hashes=sorted(set(g['engine_hash'] for g in G)))
identities=[(g['map_sha256'],g['candidate_sha256'] if g['side']=='A' else g['opponent_sha256'],g['opponent_sha256'] if g['side']=='A' else g['candidate_sha256']) for g in G];checks['duplicate_identities']=len(identities)-len(set(identities));assert checks['duplicate_identities']==0;assert checks['games']==6078 and checks['new_games']==5562
for run in set(g['run'] for g in G):
 gs=[g for g in G if g['run']==run];assert len(gs)==2*len(set(g['map'] for g in gs));assert all({g['side'] for g in gs if g['map']==mp}=={'A','B'} for mp in set(g['map'] for g in gs))
(D/'final-checks.json').write_text(json.dumps(checks,indent=2));print(checks);print('Report saved:',D/'REPORT.md')
