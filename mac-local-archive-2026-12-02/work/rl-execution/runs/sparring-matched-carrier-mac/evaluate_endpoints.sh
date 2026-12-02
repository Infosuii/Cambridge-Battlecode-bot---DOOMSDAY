set -eu
trial=runs/sparring-matched-carrier-mac
parent=race-control/v108-baseline-preflight
cli="$PWD/runtime-v5/cambc"
for arm in control treatment; do
 (
  p="$trial/$arm"
  release="$p/release"
  mkdir -p "$release/bots/submission"
  cp -R "$parent/bots/submission/src" "$release/bots/submission/"
  cp "$p/update/nn_weights.h" "$release/bots/submission/src/nn_weights.h"
  cp -P "$parent"/{cambc.toml,cmake,sdk} "$release/"
  diff -qr "$parent/bots/submission/src" "$release/bots/submission/src" >"$release/source-diff.txt" || test "$?" = 1
  test "$(wc -l < "$release/source-diff.txt" | tr -d ' ')" = 1
  (cd "$release" && "$cli" build --release submission >build.log 2>&1)
 ) &
 if [ "$arm" = control ]; then control_pid=$!; else treatment_pid=$!; fi
done
result=0
wait "$control_pid" || result=1
wait "$treatment_pid" || result=1
test "$result" = 0
relative=bots/submission/.cambc/build-release/bot-injected.wasm
python3 race-control/evaluate.py sparring-matched-carrier-mac-dev "$trial/treatment/release/$relative" --baseline "parent-trained=$trial/control/release/$relative" --opponent nnfinal=race-control/nnfinal/nnfinal.wasm --opponent wardens=mac-project/bots/jd-public-wardens-frozen/.cambc/build-release/bot-injected.wasm --opponent khiri=mac-project/bots/jd-public-khiri-frozen/.cambc/build-release/bot-injected.wasm >"$trial/eval.log" 2>&1
