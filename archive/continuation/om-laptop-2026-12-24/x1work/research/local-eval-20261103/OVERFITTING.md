# x3mf2: overfitting check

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
