# MedVision ML: malaria cell-crop research model

This folder trains, checks and exports the malaria model that the platform runs.
Everything is driven by `configs/malaria.json`; every number in that file is a
decision you should be able to explain.

**Status: research only.** The model classifies one segmented thin-smear red-blood-cell
crop as Parasitized or Uninfected (blueprint §3.2 / §6.1, Path A). It is not a patient
diagnosis and must not be used for clinical decisions.

---

## 1. One-time setup (Intel Mac, Python 3.11)

```bash
cd ~/Downloads/MedVision/ml            # wherever your repo is
python3.11 -m venv .venv-ml
source .venv-ml/bin/activate
pip install --upgrade pip
pip install -r requirements-mac.txt
python -m pytest -q                     # 9 tests: formulas + full pipeline on synthetic images
```

Requires macOS 13 (Ventura) or newer, because onnxruntime ships no older Intel wheel. Check with `sw_vers`.
PyTorch 2.2.2 is the last version built for Intel Macs, and it needs NumPy 1.x. That is
why this environment is separate from the backend's.

Open `configs/malaria.json` and check `project_root` points at your research folder
(default `~/MedVision-AI-Research`). The manifest column names are detected automatically
(`filename`/`image_path`, `label`, `biological_patient_id`/`patient_id`). If detection
fails, set them under `"columns"`.

## 2. Run the steps in order

Every step writes its evidence to `~/MedVision-AI-Research/outputs/malaria/`.
**Stop after each step, read the output, and only continue if it makes sense.**

| # | Command | What it does | Time on your Mac |
|---|---|---|---|
| 1 | `python -m medvision_ml.malaria verify` | Checks manifests against the curation-freeze checksums, finds every image, confirms no patient appears in two splits. Test labels stay sealed. | 1 min |
| 2 | `python -m medvision_ml.malaria resize-study` | Saves parasitized cells at 64/96/128/160 px so you can see which size still shows ring forms. | 1 min |
| 3 | `python -m medvision_ml.malaria train` | Computes normalisation from TRAIN only, trains the CNN, keeps the epoch with the lowest VALIDATION loss, stops early if it stops improving. | about 2–6 h |
| 4 | `python -m medvision_ml.malaria fit-safety` | On VALIDATION: calibration, threshold, abstention band. On TRAIN: input quality gate and out-of-distribution statistics. | 10–20 min |
| 5 | `python -m medvision_ml.malaria robustness` | VALIDATION performance under blur, lighting, stain, hue, JPEG, noise and half resolution, and how often the safety checks catch them. | 20–40 min |
| 6 | `python -m medvision_ml.malaria cam-audit` | Explanation maps for correct and wrong cases; measures how much attention falls on the black background. | 5 min |
| 7 | `python -m medvision_ml.malaria evaluate-test --confirm` | **Once only.** Unseals the test set, logs the access, reports metrics with patient-clustered 95% confidence intervals. | 5 min |
| 8 | `python -m medvision_ml.malaria export` | ONNX export, checks ONNX equals PyTorch on real images, writes `model_card.json` into `backend/model_store/malaria/`. | 1 min |

Run training with the laptop plugged in. If it's interrupted, just run `train` again.

## 3. What each decision is and why

| Decision | Value | Reason |
|---|---|---|
| Unit of analysis | One cell crop | That is what the labels describe. Nothing here supports a patient-level claim. |
| Split | Your frozen patient-level split | Images of one patient never appear in two splits, so test performance is not inflated by familiar patients. |
| Input size | 128 × 128 | Median NIH crop is ~130 px, so resizing barely changes small ring forms. Confirm with the resize study. |
| Normalisation | Channel mean/std from **training** images only | Using validation or test images here would leak information. |
| Augmentation | Flips, 90° rotations, ±8% brightness/contrast/saturation | A cell has no "up"; mild stain/light variation is plausible. Nothing that invents structures. |
| Architecture | 4-stage CNN, ~1.2 M parameters, global average pooling, one logit | Small enough for CPU and limited data; the design makes Grad-CAM exact and cheap (see `model.py`). |
| Loss / optimiser | BCEWithLogitsLoss, AdamW (lr 1e-3, wd 1e-4), LR halves on plateau | Standard, stable pairing for one logit. |
| Model selection | Lowest validation loss; early stopping patience 6 | Loss is a smoother signal than accuracy; never the test set. |
| Calibration | Temperature scaling on validation | One parameter, does not change the ranking (AUROC), makes "0.9" mean about 90%. |
| Threshold | Highest threshold with validation sensitivity ≥ 0.97 | A missed parasitized cell is the more dangerous error. The target is a placeholder until a clinical lead sets it (blueprint §10.4). |
| Abstention | Scores between the 99.5%-sensitivity and 99.5%-specificity points return "unable to assess", capped at 8% of validation | The model may refuse when it is genuinely unsure. Coverage is always reported. |
| Out-of-distribution | Mahalanobis distance in feature space, cut at the 99.5th percentile of validation | Flags images unlike anything seen in training (different stain, camera, not a cell). |
| Quality gate | Size, background, contrast, sharpness and colour ranges from training images | Refuses clearly unsuitable inputs before the model runs. The same code runs in the platform. |
| Statistics | Patient-clustered bootstrap (2,000 resamples) | Cells from one patient are not independent; per-image CIs would be too narrow. |

Training and the platform import **the same preprocessing and quality-gate code**
(`backend/app/ml/preprocessing.py`, `backend/app/ml/quality.py`), and the export step
proves ONNX output matches PyTorch, so what you evaluate is what the platform runs.

## 4. Reading the outputs

| File | Look for |
|---|---|
| `verify_report.json` | Counts match your curation (train 19,292 / val 4,134), `patient_overlap: none` |
| `training_history.json` | Validation loss falls then flattens; a widening gap to training loss means overfitting |
| `safety.json` | Temperature (≈1 means already calibrated), threshold, abstention rate, validation sensitivity/specificity with CIs |
| `reliability_validation.png` | After calibration the curve should sit close to the diagonal |
| `robustness.json` | Which changes hurt sensitivity, and whether the gate/OOD caught them |
| `cam_audit_validation.png`, `cam_audit.json` | Heat on the parasite, not on the black border (background share near 0) |
| `test_report.json` | Final numbers. Report them with their CIs, abstention rate and the prevalence-adjusted PPV/NPV, never accuracy alone |

## 5. Deploy the exported model

```bash
cd ~/Downloads/MedVision
git add backend/model_store/malaria
git commit -m "Malaria research model v0.1.0"
git push
```

Render rebuilds automatically. In the platform, **Model performance → Malaria** shows the
card, and the malaria workspace starts accepting uploads. Also run
`supabase/migrations/20261128000000_inference_safety.sql` in Supabase once (it stores
"unable to assess" results and their reasons).

## 6. Round 2 (improvement round) and finishing

Round 1 showed the model itself is robust, but the quality gate refused almost every slightly blurred,
darker or lower-resolution image. Round 2 (`configs/malaria_r2.json`, outputs in `outputs/malaria_r2`)
changes only:

| Change | Why |
|---|---|
| Brightness/contrast/saturation ±30% (was ±8%), plus random blur, JPEG, noise, low resolution | Round 1 lost specificity on dark (88%) and JPEG (81%) images |
| Quality gate fitted on training images **plus one augmented copy of each** | Accept the image quality the model was trained on; robustness then checks it is safe |
| Early stopping needs an improvement > 0.002 | Round 1 ran 27 epochs for gains of 0.0005 |
| `channels_last` | Same maths, about 25% faster on Intel CPUs |

Robustness now also reports **system-level** results: what the platform would actually answer after the
quality gate, the out-of-distribution check and abstention (`coverage`, answered sensitivity/specificity).

**Run it (one command, overnight, about 6-8 h):**
```bash
cd ~/Downloads/MedVision/ml && source .venv-ml/bin/activate
bash scripts/round2.sh
```
It runs: round 1 cam-audit, round 1 robustness (new measures), round 2 train, fit-safety, robustness,
cam-audit, then `compare`. Finished steps are skipped if you re-run it after an interruption.

`compare` chooses the final model with a rule written **before** round 2 was trained
(`medvision_ml/malaria/selection.py`), on validation data only. Read
`~/MedVision-AI-Research/outputs/model_selection.md`.

**Then, once:**
```bash
bash scripts/finalize.sh
```
Sealed test evaluation of the chosen model (refuses if the chosen model fails the safety floor), then
export to `backend/model_store/malaria`. Then follow `ml/DEPLOY.md`. The test seal covers every round:
evaluating a second model needs `--reason` and is recorded.

## 7. What this does NOT establish

Expert microscopy label review, external validation on other labs and microscopes, a
reader study, and Rwanda FDA / ethics approval are all still required before any
clinical use (blueprint §9, §16, §19). A good test score is necessary, not sufficient.
