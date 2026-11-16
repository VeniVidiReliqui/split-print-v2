#!/bin/zsh
# Build one board end to end:  ./build.sh 60 left
#   place + pre-route  ->  Freerouting  ->  import, pour ground  ->  DRC
# Requires KiCad 10 (macOS path below), Java 17+, and tools/freerouting-1.9.0.jar
# (https://github.com/freerouting/freerouting/releases/tag/v1.9.0 - opens a window while it routes).
# PY must be a python3 with numpy (for tools/patch_route.py).
set -e; setopt null_glob
cd "$(dirname "$0")"
V=$1; H=$2; N=split_print_v2_${V}_${H}; D=out/${V}_${H}
KICAD=${KICAD:-/Applications/KiCad/KiCad.app/Contents}
KPY=$KICAD/Frameworks/Python.framework/Versions/Current/bin/python3
KC=$KICAD/MacOS/kicad-cli
route() {   # run Freerouting with a time limit; succeed only if it wrote a session file
  rm -f $D/$N.ses
  java -jar ../tools/freerouting-1.9.0.jar -de $D/$N.dsn -do $D/$N.ses -mp ${PASSES:-100} -da "$@" > $D/freerouting.log 2>&1 &
  local pid=$! t=0
  while kill -0 $pid 2>/dev/null && [ $t -lt ${ROUTE_TIMEOUT:-300} ]; do sleep 2; t=$((t+2)); done
  kill $pid 2>/dev/null && echo "  (autorouter stopped after ${t}s)"
  [ -s $D/$N.ses ]
}
quiet() { grep -v -E "wxApp|swig/python" || true }
$KPY generate_pcb.py build $V $H 2>&1 | quiet
route -mt 1 -oit 1 || route -mt 0      # 2nd form: no post-route optimisation (it occasionally never finishes)
grep -E "Auto-routing was completed" $D/freerouting.log | cut -c40-160
$KPY generate_pcb.py finish $V $H 2>&1 | quiet
drc() { $KC pcb drc --format json --severity-all -o $D/drc.json $D/$N.kicad_pcb > /dev/null 2>&1 || true }
drc
# The autorouter usually leaves a handful of connections open around the MCU;
# tools/patch_route.py finishes those with a grid search.
for try in 1 2 3; do
  python3 -c "import json,sys; sys.exit(0 if json.load(open('$D/drc.json')).get('unconnected_items') else 1)" || break
  $KPY ../tools/dump_board.py $D/$N.kicad_pcb $D/dump.json 2>&1 | quiet
  ${PY:-python3} ../tools/patch_route.py $D/dump.json $D/drc.json $D/patch.json
  $KPY generate_pcb.py patch $V $H 2>&1 | quiet
  drc
done
# remove router leftovers (dangling duplicates of scripted tracks); patch again if that opened anything
for try in 1 2 3; do
  python3 -c "import json,sys; d=json.load(open('$D/drc.json')); sys.exit(0 if any(v['type']=='track_dangling' for v in d['violations']) else 1)" || break
  $KPY generate_pcb.py tidy $V $H 2>&1 | quiet
  drc
  if python3 -c "import json,sys; sys.exit(0 if json.load(open('$D/drc.json')).get('unconnected_items') else 1)"; then
    $KPY ../tools/dump_board.py $D/$N.kicad_pcb $D/dump.json 2>&1 | quiet
    ${PY:-python3} ../tools/patch_route.py $D/dump.json $D/drc.json $D/patch.json
    $KPY generate_pcb.py patch $V $H 2>&1 | quiet
    drc
  fi
done
rm -f $D/dump.json $D/patch.json $D/stage_unrouted.kicad_pr? $D/*.kicad_prl
python3 ../tools/drc_summary.py $D/drc.json ${SHOW:-5}
