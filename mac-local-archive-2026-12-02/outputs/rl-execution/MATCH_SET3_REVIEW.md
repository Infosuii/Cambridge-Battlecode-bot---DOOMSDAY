# Match Set 3 — v107, current engine

After deduplication: **4 wins, 16 losses across 20 distinct replay trajectories on 18 maps**. The50ZIP files contain94 replay payloads; repeats are not independent evidence. All exports identify our side asA. Opponent names are awaiting the cached platform index.

Recorded fuel-outs: ours **470**, opponents **147**. Median ours11.5/game, maximum111. These figures describe this selected live batch; they are not a matched before/after test.

Champion-body deaths: ours203, opponents153. In the16losses, ours189vs104; in the4wins,14vs49. Death causes are not classified from these snapshots.

| Map | Result | Gems: ours–enemy | Body deaths: ours–enemy | Our fuel-outs |
|---|---|---:|---:|---:|
| 00breadcrumbs.map26a | Loss | 403–1043 | 6–0 | 4 |
| 00collision.map26a | Win | 1042–821 | 3–9 | 6 |
| 00crater.map26a | Loss | 108–1008 | 35–13 | 10 |
| 00galaxy.map26a | Loss | 556–1008 | 17–4 | 32 |
| 00great-wall.map26a | Loss | 465–1071 | 0–1 | 12 |
| 00lanes.map26a | Loss | 796–1021 | 3–5 | 76 |
| 00stampede.map26a | Loss | 265–1150 | 11–9 | 16 |
| 01hooks.map26a | Win | 1009–110 | 5–38 | 6 |
| 01yellow-brick-road.map26a | Loss | 779–1011 | 35–35 | 111 |
| 02fields.map26a | Loss | 599–1022 | 8–6 | 19 |
| 02gift-wrapping.map26a | Loss | 539–1022 | 6–1 | 29 |
| 02gift-wrapping.map26a | Loss | 670–1001 | 28–10 | 44 |
| 02harvest.map26a | Win | 1027–991 | 6–2 | 30 |
| 04comb.map26a | Loss | 224–1015 | 2–3 | 44 |
| 04dunes.map26a | Loss | 560–1035 | 3–2 | 8 |
| 04meander.map26a | Loss | 763–1033 | 12–2 | 11 |
| 04meander.map26a | Win | 1002–597 | 0–0 | 6 |
| 04pinwheel.map26a | Loss | 475–1054 | 5–4 | 0 |
| 04yin-yang.map26a | Loss | 544–1024 | 5–3 | 1 |
| adgato-gemcombat1.map26a | Loss | 620–1015 | 13–6 | 5 |

## What this supports

Repeated deaths and weak resource conversion both deserve investigation. Crater has35own body deaths and108banked gems; Galaxy has17own deaths vs4. Comb ends224–1015 while our bodies still hold301gems. Those are distinct failure patterns, so a universal retreat or earlier-bank rule is not justified.

The current fresh RL block trains the existing resource-command actor on engine3; it does not directly learn combat, draft or shopping. The broader planner and combat interfaces remain separate work. No new upload is justified by this review alone.

## Limits

The files contain replays and fuel logs, not full CAMSTAT summaries. Summed predeath bags are not permanent gem losses, and banked plus final bags does not reconstruct all collection when deaths occur. Opponent identities/builds and queue conditions are not encoded. No action probabilities are present, so these files are not direct PPO trajectories. Reviewed map families have been removed from future untouched-confirmation eligibility.
