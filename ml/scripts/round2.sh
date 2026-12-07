#!/usr/bin/env bash
# Round 2, unattended (about 6-8 hours on an Intel Mac). Run from the ml folder:
#   bash scripts/round2.sh
# Safe to re-run: finished steps are skipped. Never touches the test set.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv-ml/bin/activate
OUT="$HOME/MedVision-AI-Research/outputs"
R1="$OUT/malaria"; R2="$OUT/malaria_r2"
LOG="$OUT/round2_log.txt"; mkdir -p "$OUT"
step() { echo "=== $(date '+%H:%M') $*" | tee -a "$LOG"; caffeinate -i python -m medvision_ml.malaria "$@" 2>&1 | tee -a "$LOG"; }
has_system() { [ -f "$1/robustness.json" ] && grep -q '"system"' "$1/robustness.json"; }

echo "Round 2 started $(date)" | tee -a "$LOG"
# Task 1: heatmap check for round 1
[ -f "$R1/cam_audit.json" ] || step cam-audit --config configs/malaria.json
# Round 1 robustness again with the system-level measures (old result kept as robustness_initial.json)
if ! has_system "$R1"; then
  [ -f "$R1/robustness_initial.json" ] || cp "$R1/robustness.json" "$R1/robustness_initial.json"
  step robustness --config configs/malaria.json
fi
# Round 2
[ -f "$R2/training_record.json" ] || step train --config configs/malaria_r2.json
[ -f "$R2/safety.json" ] || step fit-safety --config configs/malaria_r2.json
has_system "$R2" || step robustness --config configs/malaria_r2.json
[ -f "$R2/cam_audit.json" ] || step cam-audit --config configs/malaria_r2.json
step compare --config configs/malaria_r2.json --baseline configs/malaria.json
echo "Round 2 finished $(date). Read $OUT/model_selection.md, then run: bash scripts/finalize.sh" | tee -a "$LOG"
