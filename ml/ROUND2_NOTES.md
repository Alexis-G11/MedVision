# Malaria model: work notes, 8 Dec 2026

## Needs you (nothing else is blocked)
1. **Training must run on your Mac.** Your data and the round 1 model are only there, so I could not
   train from the cloud. Everything is prepared so it is one command:
   `bash scripts/round2.sh` overnight, then `bash scripts/finalize.sh` once.
2. **Supabase migration, git push and the live test need your accounts.** Step by step in `ml/DEPLOY.md`.
3. Optional: you never told me what the resize study showed at 128 px. I kept 128 px (unchanged), which
   is the safe choice; tell me if ring forms looked blurred.

No decision of yours is needed before running the scripts.

## What I did
- **Merged onto your GitHub version.** GitHub had small edits the earlier zip lacked (config comment, a
  settings test, the setup guide line about the grants migration, the favicon). I kept all of them and
  applied the malaria work on top. Also added `supabase/migrations/20261127000100_grants.sql`, which
  the setup guide already refers to but was missing from GitHub.
- **Round 2 code** (task 2): augmentation, quality-gate fitting, min_delta, channels_last, config
  `configs/malaria_r2.json`. Round 1 config and outputs are untouched, so both stay comparable.
- **System-level robustness** (task 3): coverage and answered sensitivity/specificity after gate, OOD
  and abstention. Round 1 is re-measured the same way by the script (old file kept as
  `robustness_initial.json`).
- **Model choice** (task 4): `compare` step with a pre-registered rule, written before round 2 is
  trained (`medvision_ml/malaria/selection.py`). Validation only.
- **Test seal across rounds** (task 5): evaluating a second round's model is refused without `--reason`.
- **Scripts:** `scripts/round2.sh` (tasks 1-4, resumable) and `scripts/finalize.sh` (tasks 5-6, stops if
  the chosen model fails the safety floor).
- **Deploy guide** (tasks 7-9): `ml/DEPLOY.md`, migration first.

## Tests run
- ML: 10 passed. The end-to-end test runs round 1 → round 2 → compare → sealed test → seal across rounds
  → export → backend loads the model and refuses a non-cell image.
- Backend: 18 passed. Frontend: type-check, lint and production build pass.

## Decisions I made
| Decision | Choice | Reason |
|---|---|---|
| Augmentation strength | ±30% light/contrast/saturation; blur ≤1.5; JPEG ≥40; noise σ≤10; downscale ≥0.5; each degradation p=0.2 | Covers the round 1 robustness conditions the model must handle; no hue shift (changes the stain itself) |
| Quality gate | Fitted on training images + one augmented copy each, 10% margin | Gate accepts what the model was trained on; robustness verifies safety |
| min_delta | 0.002 | Round 1 would have stopped at epoch 18 instead of 27 (about 3 h saved) |
| Selection floors | answered sensitivity ≥0.97 clean, ≥0.95 every answered condition; specificity ≥0.85 | Keeps the clinical priority (few missed infections) while allowing a wider gate |
| Did not automate the test evaluation inside round2.sh | Separate `finalize.sh` | It is the one irreversible step; you can read `model_selection.md` first |

## Expected timing on your Mac
round2.sh: about 6-8 h (training is ~15-20 min/epoch and should stop around epoch 15-20).
finalize.sh: about 10 min.
