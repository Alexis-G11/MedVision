#!/usr/bin/env bash
# Final steps, ONCE, after round2.sh: sealed test evaluation of the chosen model, then export to the platform.
#   bash scripts/finalize.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv-ml/bin/activate
SEL="$HOME/MedVision-AI-Research/outputs/model_selection.json"
[ -f "$SEL" ] || { echo "No model_selection.json: run scripts/round2.sh first."; exit 1; }
read -r CONFIG NEEDS_HUMAN < <(python -c "import json;d=json.load(open('$SEL'));print(d['chosen_config'], d['needs_human_decision'])")
if [ "$NEEDS_HUMAN" = "True" ]; then
  echo "STOP: the chosen model fails the safety floor (see model_selection.md). A person must decide. Nothing was run."
  exit 1
fi
echo "Chosen model: $CONFIG"
caffeinate -i python -m medvision_ml.malaria evaluate-test --confirm --config "$CONFIG" | tee "$HOME/MedVision-AI-Research/outputs/final_test_report.txt"
python -m medvision_ml.malaria export --config "$CONFIG"
echo
echo "Done. The model is in backend/model_store/malaria. Paste final_test_report.txt to Claude, then follow ml/DEPLOY.md."
