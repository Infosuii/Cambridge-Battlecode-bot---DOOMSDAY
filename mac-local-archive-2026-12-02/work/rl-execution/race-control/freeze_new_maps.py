"""Reserve current pool maps using static geometry and known exposure only."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

here = Path(__file__).resolve().parent
root = here.parent
runtime = root / "current-runtime-project"
deliverables = root.parent.parent / "outputs/rl-execution"
output = here / "current-pool-geometry"
output.mkdir()
probe = root / "mac-project/bots/jd-map-audit/.cambc/build-release/bot-injected.wasm"
old = json.loads((deliverables / "EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
replays = json.loads((root / "match-set3/full_review.json").read_text())["matches"]
exposed = {m["file"] for m in old}
exposed.update(name for replay in replays for name in replay["map_exact_matches"])


def name_key(name):
    stem = Path(name).stem
    return re.sub(r"-?v\d+$", "", re.sub(r"^\d+", "", stem))


def geometry(path):
    folder = output / path.stem
    command = [
        str(root / "runtime-v5/cambc"), "__run-match", "--rounds", "1",
        "--map", str(path), "--outdir", str(folder), "--json",
        "--fuel-quantum", "20000000", "--log-limit", "1048576",
        "--label", "geometry", "--language", "cpp", str(probe),
        "--", "--label", "geometry", "--language", "cpp", str(probe),
    ]
    subprocess.run(command, cwd=runtime, check=True, capture_output=True, timeout=60)
    log = (folder / "team-a.stdout").read_text()
    headers = [line for line in log.splitlines() if line.startswith("JDMAP ")]
    tiles = [line for line in log.splitlines() if line.startswith("JDTILES ")]
    assert len(headers) == len(tiles) == 1, path.name
    _, width, height, _ = headers[0].split()
    grid = np.frombuffer(bytes.fromhex(tiles[0].split()[1]), dtype=np.uint8)
    assert int(grid.max()) < 64, path.name
    grid = grid.reshape(int(height), int(width))
    return path, grid


def variants(grid):
    for flip in (False, True):
        for angle in range(4):
            shaped = np.rot90(np.fliplr(grid) if flip else grid, angle)
            yield shaped
            yield (shaped & 15) | ((shaped & 16) << 1) | ((shaped & 32) >> 1)


def similarity(left, right_variants):
    best = 0.0
    for right in right_variants:
        if left.shape != right.shape:
            continue
        union = np.count_nonzero(left | right)
        mismatches = np.count_nonzero(left != right)
        best = max(best, 1 - mismatches / union if union else 1.0)
    return best


with ThreadPoolExecutor(max_workers=2) as pool:
    geometries = dict((path.name, (path, grid))
                      for path, grid in pool.map(geometry, sorted((runtime / "maps").glob("*.map26a"))))
assert exposed <= geometries.keys(), exposed - geometries.keys()
retained = []
rejected = {}
reference = {name: list(variants(geometries[name][1])) for name in sorted(exposed)}
for name, (path, grid) in geometries.items():
    if name in exposed:
        continue
    same_name = next((other for other in reference if name_key(other) == name_key(name)), None)
    if same_name is not None:
        rejected[name] = dict(related=same_name, reason="normalized name")
        continue
    closest, score = max(((other, similarity(grid, alternatives))
                          for other, alternatives in reference.items()), key=lambda x: x[1])
    if score >= 0.9:
        rejected[name] = dict(related=closest, similarity=score, reason="near terrain variant")
        continue
    retained.append(dict(file=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         family=name_key(name), width=grid.shape[1], height=grid.shape[0],
                         closest_checked_layout=closest, similarity=score))
    reference[name] = list(variants(grid))

manifest = dict(
    status="FROZEN_BEFORE_NEW_PANEL_GAMEPLAY",
    purpose="Final fixed checkpoint evaluation. Keep outcomes out of checkpoint selection.",
    scope="Current pool, excluding old manifest and known Match Set 3 maps. External exposure cannot be established from these files.",
    filter="Reject normalized aliases and >=90% categorical terrain agreement over occupied tiles after rotations, reflections and team swaps. Also compare retained maps to each other. Terrain-only heuristic cannot exclude all near variants.",
    pool_maps=len(geometries), excluded_known=sorted(exposed), rejected=rejected, maps=retained,
)
(here / "new-map-panel.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(dict(pool=len(geometries), known=len(exposed), rejected=rejected, reserved=len(retained))))
