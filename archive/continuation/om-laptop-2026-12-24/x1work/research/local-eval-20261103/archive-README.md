# Four bots for local testing (3 Nov 2026)

Each zip is a full submission bundle (`src/`), built with cambc 4.0.0 / engine 2.0.0. Build hashes are the sha256 of
`cambc build <bot> --release` (first 12 hex digits).

| Zip | What it is | Build | Evidence so far |
|---|---|---|---|
| `v92.zip` | **v92**, the reference (platform v75 / v80) | 5704d7ba41ac | ladder duel vs the 12 teams that beat us most: 57 / 120 |
| `earlybank_v99.zip` | **Early bank** = v92 + portfolio profile 4 on every map: bank at 0.6x the usual bag size until round 400 (platform v99) | ee1c6069d21c | ladder duel (pinned, clean): 51 / 120 (v92 57; +15 / -21 games); ahead of v92 on C2 / C3 / C7 maps, behind on C1 / C4 / C5 |
| `x3mf2.zip` | **x3mf2** = v92 + per-map knob table for 25 maps (13 from J022 + 12 weak ladder maps from J023) | 711886abdda7 | local head-to-head vs v92: 105 / 172 (61%); ladder duel: 50 / 120 vs v92 52 (118 / 120 games identical) |
| `v92vesper.zip` | **Vesper draft** = v92, drafting in the order of the teams rated >= 2000 that beat us: Vesper Vale, Marcella, Heart of Ruin, Vendetta, Ryth, then Tavi, Willow, Cassi + Issac, Varg, Ren, Stellar, Prism (switch `X1_DRAFT_WIN`) | 5f217ae19dac | untested beyond a 6-game check (drafts as intended, no faults, normal fuel). Winners pick Vesper Vale in 66-84% of games in every map category; we picked her 0-53% |

Notes:
- `earlybank_v99` and `v92vesper` are x3 builds whose other settings are v92's (x3's default build is byte-identical
  to v92). On maps that need gap crossings, v92's mobility draft still runs before the Vesper order.
- Local results against v92 have not predicted the ladder (x3mf: +30 locally, level on the ladder). Treat local tests
  as a check for regressions, faults and fuel; the paired ladder duel decides.

## Suggested local tests

Each candidate against v92 on the 86-map competition pool, both sides (172 games), plus faults and fuel-outs. With the
repository (`neural-full-stack`, branch `build/z-plan`) and the bots unpacked into `bots/<name>/src`:

```bash
python tools/dz.py smoke --name t-earlybank-v92 --pool --map-dir maps/ladder-pool --opponent v92 --candidate-bot earlybank_v99 --workers 8
python tools/dz.py smoke --name t-x3mf2-v92 --pool --map-dir maps/ladder-pool --opponent v92 --candidate-bot x3mf2 --workers 8
python tools/dz.py smoke --name t-vesper-v92 --pool --map-dir maps/ladder-pool --opponent v92 --candidate-bot v92vesper --workers 8
```

Results land in `research/dz/runs/<name>/results.json` (wins, per-game outcome, faults, fuel-outs). Map categories
for a per-category breakdown: `research/x3/atlas/categories.json` on `build/z-plan`.
