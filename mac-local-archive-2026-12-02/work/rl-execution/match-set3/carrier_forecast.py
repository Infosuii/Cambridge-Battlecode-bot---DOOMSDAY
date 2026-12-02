"""Measure whether recent enemy motion predicts risk under simulated observation loss."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import statistics

parser = argparse.ArgumentParser()
parser.add_argument("positions", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--export-table", type=Path)
args = parser.parse_args()
paths = sorted(args.positions.glob("*.positions.json.gz"))
assert len(paths) == 20, "Wait for the complete deduplicated replay batch"

horizon = 5
radius = 5
sample_stride = 4
prior_observations = 20
families = defaultdict(Counter)


def distance(a, b):
    return max(abs(a[2] - b[2]), abs(a[3] - b[3]))


for path in paths:
    with gzip.open(path, "rt") as fp:
        match = json.load(fp)
    family = Path(match["map"][0]).stem.lstrip("0123456789")
    if family.startswith("adgato-gemcombat"):
        family = "adgato-gemcombat"
    frames = {f[0]: {champion[0]: champion for champion in f[1:]} for f in match["frames"]}
    for tick, current in frames.items():
        if tick % sample_stride or tick - 2 not in frames or tick + horizon not in frames:
            continue
        prior, future = frames[tick - 2], frames[tick + horizon]
        carriers = [c for c in current.values() if c[1] == 0 and c[4] >= 20 and c[0] in prior]
        for carrier in carriers:
            for enemy in current.values():
                if enemy[1] == carrier[1] or enemy[0] not in prior:
                    continue
                old_enemy = prior[enemy[0]]
                now = distance(carrier, enemy)
                # Distance is a proxy for being observed. Walls and bushes can hide targets
                # within this radius, so this experiment estimates value under ideal sightings.
                if now > 7 or distance(prior[carrier[0]], old_enemy) > 7:
                    continue
                movement = distance(carrier, old_enemy) - now
                trend = -1 if movement < 0 else 1 if movement > 0 else 0
                later = future.get(enemy[0])
                hit = later is not None and distance(carrier, later) <= radius
                families[family][(now, trend, int(hit))] += 1

assert len(families) >= 10
all_observations = sum(families.values(), Counter())
per_family = []
for family, held in sorted(families.items()):
    train = all_observations - held
    distance_count, distance_hits = Counter(), Counter()
    motion_count, motion_hits = Counter(), Counter()
    for (dist, trend, hit), count in train.items():
        distance_count[dist] += count
        distance_hits[dist] += count * hit
        motion_count[dist, trend] += count
        motion_hits[dist, trend] += count * hit

    loss = Counter()
    total = sum(held.values())
    for (dist, trend, hit), count in held.items():
        p_distance = (distance_hits[dist] + 1) / (distance_count[dist] + 2)
        p_motion = (motion_hits[dist, trend] + prior_observations * p_distance) / (
            motion_count[dist, trend] + prior_observations
        )
        for method, p in (("distance_only", p_distance), ("distance_and_motion", p_motion)):
            loss[method] += count * (p - hit) ** 2
    per_family.append(dict(family=family, observations=total,
                           distance_only=loss["distance_only"] / total,
                           distance_and_motion=loss["distance_and_motion"] / total))

report = dict(
    scope="Retrospective prediction on replay positions, with simulated loss of observations. Grouped leave-one-map-family-out fits.",
    target=f"An enemy alive within {radius} tiles of the carrier's current tile in {horizon} rounds.",
    caveats=["Geometric proximity is a sighting proxy. Engine visibility and movement along a future carrier route were not reconstructed.",
             "Repeated observations within each map are dependent, so summary averages weight families equally.",
             "Prediction quality does not demonstrate a win or fuel improvement."],
    replay_count=len(paths), observations=sum(all_observations.values()),
    mean_distance_only=statistics.mean(x["distance_only"] for x in per_family),
    mean_distance_and_motion=statistics.mean(x["distance_and_motion"] for x in per_family),
    families=per_family,
)
if args.export_table is not None:
    lookup = []
    for dist in range(8):
        distance_samples = sum(all_observations[dist, trend, hit] for trend in (-1, 0, 1) for hit in (0, 1))
        distance_hits = sum(all_observations[dist, trend, 1] for trend in (-1, 0, 1))
        prior = (distance_hits + 1) / (distance_samples + 2)
        row = []
        for trend in (-1, 0, 1):
            hits = all_observations[dist, trend, 1]
            count = hits + all_observations[dist, trend, 0]
            row.append(round(255 * (hits + prior_observations * prior) / (count + prior_observations)))
        lookup.append(row)
    with args.export_table.open("x") as fp:
        json.dump(lookup, fp)
        fp.write("\n")
with args.output.open("x") as fp:
    json.dump(report, fp, indent=2)
    fp.write("\n")
print(json.dumps({k: v for k, v in report.items() if k != "families"}))
