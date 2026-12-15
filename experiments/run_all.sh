#!/bin/bash
# Runs the WHOLE second experiment campaign (identical payload, 10 runs)
# in one go: baseline, 20 ms delay, 2% loss, 5 clients and 20 clients.
# Results go to experiments/results_v2/ (the old results/ folder is kept).
#
# Before running:   ~/twin-project/start_all.sh   (everything must show OK)
# Run with:         cd ~/twin-project/experiments && ./run_all.sh
# It asks for your Ubuntu password once (needed for tc netem).
# Takes about 4 hours. Leave the laptop plugged in and do not let it sleep.

set -u
cd "$(dirname "$0")"
OUT=results_v2
REPEATS=${REPEATS:-10}
DURATION=${DURATION:-60}
mkdir -p "$OUT"

sudo -v || exit 1
# keep sudo alive while the experiments run
( while true; do sudo -n true; sleep 50; kill -0 "$$" 2>/dev/null || exit; done ) 2>/dev/null &
KEEP=$!
trap 'sudo ./netem.sh off >/dev/null; kill $KEEP 2>/dev/null' EXIT

run() {                       # run <label> <clients> <netem args...>
  label=$1; clients=$2; shift 2
  echo
  echo "================ $label  (clients=$clients, netem: ${*:-off}) ================"
  if [ $# -gt 0 ]; then sudo ./netem.sh on "$@"; else sudo ./netem.sh off; fi
  python3 run_experiments.py --label "$label" --clients "$clients" \
      --duration "$DURATION" --repeats "$REPEATS" --outdir "$OUT" || echo "!! $label had errors"
  sudo ./netem.sh off > /dev/null
  python3 analyze.py --label "$label" --dir "$OUT"
}

START=$(date +%s)
run baseline  1
run delay20   1 20ms 0%
run loss2     1 0ms 2%
run clients5  5
run clients20 20

echo
echo "================ statistics ================"
python3 stats_tests.py --dir "$OUT"
python3 compare_conditions.py --dir "$OUT"
python3 run_level_stats.py --dir "$OUT"
echo
echo "All done in $(( ($(date +%s) - START) / 60 )) minutes. Results are in experiments/$OUT/"
