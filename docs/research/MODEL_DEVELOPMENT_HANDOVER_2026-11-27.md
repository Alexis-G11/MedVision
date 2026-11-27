# MEDVISION AI
## Complete Project Handover and Continuation Guide

**Project:** MedVision AI  
**Current focus:** Malaria microscopy image classification  
**Project stage:** Dataset curation completed, CNN foundations introduced, image representation and preprocessing underway  
**Handover date:** 27 November 2026  
**Development environment:** macOS, VS Code, Python 3.11.9, Jupyter Notebook  
**Project owner:** Alexis Praise George

---

# 1. PROJECT OVERVIEW

MedVision AI is a medical imaging artificial intelligence research project focused on exploring deep learning techniques for medical image classification.

The current active research component is malaria microscopy image classification.

The initial goal is to develop a CNN-based image classifier that can distinguish between two image classes:

1. Parasitized: microscopy images labelled as containing malaria parasites.
2. Uninfected: microscopy images labelled as uninfected.

The project is intended to demonstrate a structured, evidence-based machine learning development process, including:

- Dataset acquisition and verification.
- Data curation and quality assessment.
- Patient-level dataset splitting.
- Image preprocessing.
- CNN architecture development.
- Model training and optimization.
- Model evaluation.
- Error analysis.
- Explainability experiments.
- Documentation and reproducibility.
- Future backend integration.

IMPORTANT: This is a research and educational project. A successful experimental classifier must not be represented as a clinically validated diagnostic system. Clinical validation, expert review, external validation, regulatory considerations, and appropriate healthcare workflow assessment would be necessary before any real clinical use.

# 2. PROJECT PHILOSOPHY AND DEVELOPMENT EXPECTATIONS

The project owner wants to understand and independently explain every technical decision.

Do not simply provide code and tell the owner to execute it.

For every development stage:

1. Explain the underlying concept.
2. Explain why it is important.
3. Explain why a particular approach is being selected.
4. Discuss relevant alternatives and their trade-offs.
5. Provide manageable code sections.
6. Explain important code statements.
7. Ask the owner to run the code.
8. Interpret the actual outputs together.
9. Identify errors and troubleshoot them systematically.
10. Document the methodology, findings, decisions, and limitations.

The owner wants to become capable of defending the project in technical interviews and explaining it to researchers, developers, and healthcare stakeholders.

Maintain detailed documentation throughout the project, not just at the end.

Every important decision must have a reason and supporting evidence.

# 3. PROJECT DIRECTORY AND ENVIRONMENT

Project root:

`/Users/alexispgeorge/MedVision-AI-Research`

Development environment:

- Operating system: macOS.
- Editor: Visual Studio Code.
- Python: 3.11.9.
- Virtual environment: `.venv`.
- Notebook environment: Jupyter Notebook in VS Code.
- RAM: 8 GB or less.
- Hardware: Intel integrated graphics.
- Image library: Pillow 13.0.0.
- NumPy, Matplotlib, and PyTorch are intended for the image processing and model development stages. Inspect the actual installed versions before relying on any assumptions about the environment.

The project has the following relevant directory structure:

```text
MedVision-AI-Research/
│
├── datasets/
│   └── malaria/
│       ├── raw/
│       │   ├── cell_images.zip
│       │   ├── patientid_cellmapping_parasitized.csv
│       │   ├── patientid_cellmapping_uninfected.csv
│       │   └── malaria_cell_classification_code.zip
│       │
│       ├── cell_images/
│       │   ├── Parasitized/
│       │   └── Uninfected/
│       │
│       ├── manifests/
│       │   ├── malaria_patient_image_mapping.csv
│       │   ├── malaria_corrected_patient_mapping.csv
│       │   ├── malaria_final_patient_mapping.csv
│       │   ├── malaria_biological_patient_summary_v2.csv
│       │   ├── malaria_near_duplicate_candidates.csv
│       │   ├── malaria_cross_class_priority.csv
│       │   ├── malaria_near_duplicate_visual_review.csv
│       │   ├── malaria_image_quality_audit_v2.csv
│       │   ├── malaria_image_split_manifest.csv
│       │   ├── malaria_patient_split_manifest.csv
│       │   ├── malaria_split_summary.csv
│       │   ├── malaria_train_manifest.csv
│       │   ├── malaria_validation_manifest.csv
│       │   └── malaria_test_manifest.csv
│       │
│       └── curation_freeze/
│           ├── manifest_checksums.sha256
│           └── image_checksums.sha256
│
├── scripts/
│   ├── check_malaria_near_duplicates.py
│   ├── classify_malaria_near_duplicates.py
│   ├── record_malaria_near_duplicate_review.py
│   ├── fix_malaria_biological_patient_ids.py
│   ├── validate_malaria_final_mapping.py
│   ├── create_malaria_patient_splits.py
│   └── final_malaria_curation_audit.py
│
├── notebooks/
│   └── 01_image_representation.ipynb
│
└── .venv/
```

There may be additional scripts and files. Inspect the actual directory before creating or overwriting anything.

## Important notebook path detail

The notebook is located inside:

`MedVision-AI-Research/notebooks/`

Therefore:

```python
from pathlib import Path

PROJECT_ROOT = Path.cwd().parent
```

The dataset path should be constructed as:

```python
DATASET_DIR = (
    PROJECT_ROOT
    / "datasets"
    / "malaria"
    / "cell_images"
)
```

Using `Path.cwd()` alone originally caused an error because it pointed inside `notebooks`, making Python search for a nonexistent `notebooks/datasets` directory.

The corrected path was verified successfully:

```text
Project root: /Users/alexispgeorge/MedVision-AI-Research
Dataset path: /Users/alexispgeorge/MedVision-AI-Research/datasets/malaria/cell_images
Dataset exists: True
Parasitized folder exists: True
Number of images: 13779
```

# 4. DATASET SOURCE AND INITIAL INVENTORY

The malaria dataset contains microscopy cell images and patient mapping information.

Raw source files:

- `cell_images.zip`
- `patientid_cellmapping_parasitized.csv`
- `patientid_cellmapping_uninfected.csv`
- `malaria_cell_classification_code.zip`

The main image archive was verified.

Results:

| Measurement | Result |
|---|---:|
| ZIP entries | 27,563 |
| PNG images | 27,558 |
| Parasitized images | 13,779 |
| Uninfected images | 13,779 |
| Total images | 27,558 |
| Archive integrity | Passed |

The research code archive also passed its ZIP integrity check.

The image dataset is balanced at the overall image level.

Important: image-level balance does not automatically mean patient-level balance or independent observations.

# 5. COMPLETED DATASET CURATION

Dataset curation was deliberately performed before model training.

The objective was to establish the integrity, traceability, organization, and research-training suitability of the dataset.

## 5.1 Source archive verification

Both ZIP archives passed integrity checks.

The image archive contained 27,558 PNG files.

No archive corruption was identified.

## 5.2 Patient mapping reconciliation

The two patient mapping CSV files contained Python list payloads.

They were parsed using `ast.literal_eval`.

Initial results:

| Measurement | Parasitized | Uninfected |
|---|---:|---:|
| Original patient IDs | 151 | 201 |
| Mapped images | 13,779 | 13,779 |

Combined reconciliation:

- 27,558 unique filenames.
- Missing archive images: 0.
- Images without a mapping: 0.
- Duplicate mapping entries: 0.
- Conflicting labels: 0.
- Conflicting patient assignments: 0.

All images were accounted for in the mapping evidence.

## 5.3 Exact duplicate detection

SHA-256 hashes were generated for all 27,558 images.

Results:

- Unique image hashes: 27,558.
- Exact duplicate groups: 0.
- Extra duplicate files: 0.

No exact duplicate file content was identified.

## 5.4 Biological patient reconciliation

The original mapping included separate acquisition identifiers that needed reconciliation.

Two identifiers were merged into one biological patient group:

- `C47P8thinOriginalOlympusCX21`
- `C47P8thin_Original_Motic`

Canonical biological patient identifier:

`C47P8thin`

Original identifiers were preserved in the records.

Final result:

- 200 mapping-based biological patient groups.
- 27,558 images.
- 13,779 Parasitized.
- 13,779 Uninfected.

Important limitation:

These are mapping-based biological patient groups. The grouping has not been independently verified against hospital or clinical source records. Do not describe the 200 groups as independently confirmed biological patients.

## 5.5 Near-duplicate screening

A custom near-duplicate screening process was implemented.

Script:

`scripts/check_malaria_near_duplicates.py`

Method:

- 64-bit difference hash (dHash).
- Hamming distance.
- Threshold: distance less than or equal to 4.
- BK-tree for efficient candidate search.

All 27,558 images were processed.

Candidate results:

| Candidate category | Count |
|---|---:|
| Total candidate pairs | 192,155 |
| Cross-class | 18,203 |
| Different patient, same class | 171,480 |
| Same patient, same class | 2,472 |
| Missing mapping | 0 |

Cross-class dHash distances:

| Distance | Candidate pairs |
|---|---:|
| 0 | 6 |
| 1 | 171 |
| 2 | 1,000 |
| 3 | 4,066 |
| 4 | 12,960 |

The highest-priority cross-class candidates were selected for visual screening.

Contact sheets were generated and reviewed.

Review covered 18 sheets and 177 highest-priority pairs, focusing on distances 0 and 1.

Findings:

- No convincing exact cross-class duplicates were identified through thumbnail screening.
- No definite incorrect labels were identified through this screening.
- No images were removed or relabeled.
- Repeated images can occur across candidate comparisons, so 177 reviewed pairs do not represent 177 independent images.

The results were documented in:

`malaria_near_duplicate_visual_review.csv`

Important limitations:

- A dHash match is not proof of identical image content.
- SHA-256 is the evidence used for exact file identity.
- Visual thumbnail review is not equivalent to expert microscopy annotation review.
- No definite errors identified does not prove that all labels are correct.
- Qualified microscopy expert review remains outstanding.

## 5.6 Image quality audit

The entire image dataset was audited using Pillow.

Script:

`run_malaria_quality_audit.py`

Results:

| Audit item | Result |
|---|---:|
| Images audited | 27,558 |
| Successfully decoded | 27,558 |
| Decoding failures | 0 |
| Images with RGB mode | 27,558 |
| Distinct dimensions | 1,627 |
| Dimension review flags | 9 |
| Low-variation flags | 0 |

Nine unusual dimension records were flagged.

Parasitized:

- 70 × 46
- 46 × 79
- 55 × 40
- 364 × 340
- 394 × 241
- 208 × 382
- 247 × 385

Uninfected:

- 64 × 49
- 49 × 58

The nine images were visually inspected using a contact sheet.

No obvious technical defect was identified. All nine were provisionally retained.

Their unusual dimensions were documented rather than treated as automatic reasons for exclusion.

This was a technical image-quality review, not expert microscopy annotation validation.

## 5.7 Corrected biological patient mapping

An inconsistency was discovered between shortened case identifiers in one corrected mapping and full biological patient identifiers in the patient summary.

A correction script was developed:

`scripts/fix_malaria_biological_patient_ids.py`

It reconciled original patient IDs against the canonical biological IDs in the summary file.

Final mapping:

`malaria_final_patient_mapping.csv`

Results:

- 27,558 image records.
- 200 biological patient groups.
- 0 missing biological patient IDs.

Validation script:

`scripts/validate_malaria_final_mapping.py`

Validation results:

```text
Mapping rows: 27558
Biological patients: 200
Unique image filenames: 27558
Missing patient IDs: 0
Unmatched summary records: 0
Parasitized count mismatches: 0
Uninfected count mismatches: 0

VALIDATION PASSED
```

This proves internal consistency with the available mapping evidence, not external clinical identity verification.

# 6. PATIENT-LEVEL TRAINING, VALIDATION, AND TEST SPLITS

Patient-level splitting was implemented to reduce data leakage.

The project must not split images randomly without considering patient grouping.

Why?

Images from the same patient may share visual characteristics. If images from one patient appear in both training and test sets, model evaluation can become overly optimistic.

The final split script:

`scripts/create_malaria_patient_splits.py`

uses:

- Patient-level assignment.
- Patient profile stratification.
- Exact patient quotas.
- Randomized greedy assignment.
- Within-profile swap refinement.
- Random seed 42.
- 1,000 trials.
- 250 swap attempts per trial.

Patient profiles:

- 150 patients with both classes.
- 50 patients with uninfected images only.

Exact patient quotas:

| Profile | Train | Validation | Test |
|---|---:|---:|---:|
| Both classes | 105 | 23 | 22 |
| Uninfected only | 35 | 7 | 8 |
| Total | 140 | 30 | 30 |

Final image-level results:

| Split | Patients | Total images | Parasitized | Uninfected | Percentage |
|---|---:|---:|---:|---:|---:|
| Train | 140 | 19,292 | 9,646 | 9,646 | 70.01% |
| Validation | 30 | 4,134 | 2,067 | 2,067 | 15.00% |
| Test | 30 | 4,132 | 2,066 | 2,066 | 14.99% |
| Total | 200 | 27,558 | 13,779 | 13,779 | 100% |

All checks passed:

- Total image reconciliation.
- Unique image filenames.
- No patient leakage between splits.
- Patient count validation.
- Patient profile stratification.
- Class preservation.
- Per-split reconciliation.

Generated manifests:

```text
malaria_image_split_manifest.csv
malaria_patient_split_manifest.csv
malaria_split_summary.csv
malaria_train_manifest.csv
malaria_validation_manifest.csv
malaria_test_manifest.csv
```

The test set must remain untouched during model development and hyperparameter tuning.

Only use the training set for parameter learning.

Use validation data for model selection and tuning.

Use the test set for final evaluation after development decisions are complete.

# 7. DATASET EXTRACTION AND FINAL AUDIT

The archive was extracted into:

`datasets/malaria/cell_images/`

On-disk counts:

- Parasitized: 13,779 PNG files.
- Uninfected: 13,779 PNG files.

The final audit script:

`scripts/final_malaria_curation_audit.py`

passed.

Verified:

- Required directories and manifests exist.
- Master manifest contains 27,558 records.
- Filenames are unique.
- 200 biological patient groups exist.
- Class counts are correct.
- On-disk image counts match manifests.
- No duplicate filenames across class directories.
- No missing manifest images.
- No unexpected PNG images outside the manifest.
- Images are stored in their correct class folders.
- All 27,558 images decode successfully.
- No patient appears across multiple splits.
- Patient manifest contains 200 unique records.
- Patient and image manifests match.
- Split assignments match.
- Expected split counts are correct.
- Every split has equal class counts.
- Split summary reconciles.

Final audit completed successfully.

# 8. DATASET FREEZE AND CHECKSUMS

A curation freeze directory was created:

`datasets/malaria/curation_freeze/`

Manifest checksum file:

`manifest_checksums.sha256`

It contains SHA-256 checksums for seven key manifests:

- `malaria_final_patient_mapping.csv`
- `malaria_image_split_manifest.csv`
- `malaria_patient_split_manifest.csv`
- `malaria_split_summary.csv`
- `malaria_train_manifest.csv`
- `malaria_validation_manifest.csv`
- `malaria_test_manifest.csv`

All seven manifest checksums were verified successfully.

Image checksum file:

`image_checksums.sha256`

It contains 27,558 SHA-256 entries, matching the total image count.

The user reported successful checksum verification, and the checksum line count was independently checked as 27,558.

The dataset freeze is considered complete.

Important: checksums detect changes when files are reverified. They do not provide a backup, enforce read-only access, or prevent files from changing.

Do not modify frozen source images, mappings, or split assignments without documenting the change and creating a new version of the evidence.

# 9. DATASET CURATION CONCLUSION

The malaria dataset has passed the implemented technical and structural curation checks and is prepared for controlled research model development.

Evidence supports:

- Archive integrity.
- Complete image-to-mapping reconciliation.
- No exact duplicate image files.
- Internally consistent patient mapping.
- Near-duplicate candidate screening.
- Technical image decoding and quality checks.
- Patient-level split integrity.
- Correct on-disk organization.
- Reproducible checksum evidence.

However, important limitations remain:

1. Biological patient groupings have not been independently verified against clinical records.
2. Expert microscopy annotation review is still outstanding.
3. Dataset licensing and permissions for external reuse or commercial applications must be investigated.
4. Near-duplicate screening cannot prove annotation correctness.
5. Technical image quality does not establish clinical suitability.
6. A patient-level split does not establish external generalization to other hospitals or microscopy settings.

Curation approval means research-training readiness only. It does not mean clinical validation or hospital deployment approval.

# 10. CNN FOUNDATIONS ALREADY TAUGHT

The owner has completed an introductory lesson on CNNs.

Topics covered:

## 10.1 What is a CNN?

A Convolutional Neural Network is a neural network designed to process grid-like data, including images.

It learns spatial features using convolution operations.

## 10.2 Image representation

A colour image contains pixels with RGB channel values.

An RGB pixel contains:

- Red.
- Green.
- Blue.

Each channel commonly ranges from 0 to 255 in an 8-bit image.

## 10.3 Tensor representation

PyTorch commonly uses:

`[channels, height, width]`

Example:

`[3, 224, 224]`

This represents:

- 3 channels.
- 224 pixels in height.
- 224 pixels in width.

A batch of 32 images:

`[32, 3, 224, 224]`

## 10.4 Convolution

Convolution uses filters or kernels to detect visual patterns.

Examples include edges, curves, textures, and more complex feature combinations.

## 10.5 Pooling

Pooling reduces spatial dimensions while retaining important activations.

Max pooling retains the largest activation within each local region.

## 10.6 ReLU

ReLU is an activation function:

`f(x) = max(0, x)`

## 10.7 Training process

The following process was introduced:

1. Input images.
2. Forward propagation.
3. Prediction.
4. Loss calculation.
5. Backpropagation.
6. Optimizer update.
7. Repetition over training batches.

## 10.8 Loss function

The loss function measures the difference between predictions and actual labels.

Binary cross-entropy was introduced:

`L = -[y log(p) + (1-y) log(1-p)]`

For a positive label of 1 and prediction of 0.8, the binary cross-entropy loss is approximately 0.223.

## 10.9 Backpropagation and optimizer

Backpropagation calculates gradients.

The optimizer uses those gradients to update model parameters.

Examples of optimizers include:

- SGD.
- Adam.
- AdamW.

## 10.10 Training terminology

The owner has been introduced to:

- Epoch.
- Batch size.
- Training.
- Inference.
- Model parameters.
- Gradients.
- Loss.

The training set contains 19,292 images. With a batch size of 32, this would produce approximately 603 batches per epoch if all images are used and the final incomplete batch is retained.

# 11. CURRENT HANDS-ON LEARNING STAGE

The active notebook is:

`notebooks/01_image_representation.ipynb`

The current learning stage is:

**Image Representation and Preprocessing**

The owner is learning how an image becomes numerical information that a neural network can process.

The lesson sequence is:

1. Load an actual microscopy image.
2. Inspect dimensions and colour channels.
3. Convert the image into a NumPy array.
4. Inspect individual pixel values.
5. Understand normalization.
6. Understand resizing.
7. Convert images into PyTorch tensors.
8. Build a reusable preprocessing pipeline.

## 11.1 Completed practical work

The first actual image was successfully loaded.

Filename:

`C100P61ThinF_IMG_20150918_144104_cell_162.png`

Observed properties:

| Property | Value |
|---|---|
| Format | PNG |
| Mode | RGB |
| Width | 142 |
| Height | 148 |
| NumPy shape | (148, 142, 3) |
| Data type | uint8 |
| Minimum pixel value | 0 |
| Maximum pixel value | 232 |

Pixel observations:

Top-left pixel:

`[0, 0, 0]`

Center pixel:

`[210, 145, 153]`

Another pixel:

`[216, 149, 158]`

Interpretation:

- The top-left pixel is black because all three RGB values are zero.
- The center pixel represents a pinkish colour.
- Each RGB pixel contains three channel values.
- The image contains 148 × 142 × 3 = 63,048 channel values.

The array conversion was:

```python
import numpy as np

image_array = np.array(image)

print("Array shape:", image_array.shape)
print("Data type:", image_array.dtype)
print("First pixel:", image_array[0, 0])
print("Minimum pixel value:", image_array.min())
print("Maximum pixel value:", image_array.max())
```

Important distinction:

Pillow and NumPy use:

`(height, width, channels)`

PyTorch commonly uses:

`(channels, height, width)`

## 11.2 Last point reached

The last assistant message asked the owner to answer three conceptual questions:

1. Why does NumPy return `(148, 142, 3)` instead of `(3, 148, 142)`?
2. What does a pixel value such as `[120, 80, 90]` represent?
3. Why does an RGB image need three numerical values for each pixel?

The owner has not yet submitted these answers.

The next assistant should first review these answers if provided. If the owner wants to continue immediately, briefly check understanding and then proceed.

# 12. EXACT NEXT DEVELOPMENT LESSON

The next topic is image normalization and resizing.

Do not jump straight into CNN model training.

## Lesson A: Image normalization

Explain:

- Why pixel values are initially between 0 and 255.
- What floating-point numbers are.
- Why normalization is commonly used.
- How dividing by 255 converts values to approximately 0 through 1.
- How normalization affects numerical representation.
- Why the chosen normalization must be consistent between training, validation, and inference.

Example:

Original RGB pixel:

`[210, 145, 153]`

After dividing by 255:

`[0.824, 0.569, 0.600]`

The owner should implement normalization and inspect the output.

Discuss the difference between simple scaling to [0, 1] and channel-wise standardization using mean and standard deviation.

Do not select normalization constants without explaining and documenting why they are appropriate for this dataset and model.

## Lesson B: Image resizing

The malaria dataset contains 1,627 distinct image dimensions.

CNN batching requires compatible tensor dimensions.

Explain:

- Why images are resized.
- What interpolation means.
- Bilinear and nearest-neighbour interpolation.
- How resizing can change small visual structures.
- Why the chosen input resolution is an experimental design decision.

Do not assume that 224 × 224 is automatically the best resolution.

The microscopy images contain small structures. Resolution selection should consider the size and preservation of relevant visual details, memory constraints, and experimental performance.

Investigate possible resolutions such as 128 × 128 and 224 × 224, but do not resize the entire frozen dataset prematurely.

Use experiments on a few images first.

## Lesson C: PyTorch tensors

Explain:

- What a tensor is.
- How tensors differ from NumPy arrays.
- How to convert an image into a tensor.
- How to rearrange HWC into CHW.
- Why floating-point tensors are used.
- How batches are represented.

Expected single-image shape after appropriate preprocessing:

`[3, H, W]`

Expected batch shape:

`[batch_size, 3, H, W]`

## Lesson D: Build the preprocessing pipeline

Once the individual operations are understood, implement a reusable pipeline.

It should include:

- Image loading.
- RGB verification.
- Resizing.
- Tensor conversion.
- Normalization.

Keep the original dataset and its frozen manifests unchanged.

Use manifest-driven image paths and labels. Avoid relying on arbitrary directory ordering as the source of ground-truth labels.

# 13. MODEL DEVELOPMENT ROADMAP

Do not begin training until the preprocessing stage and experimental design are documented and reviewed.

The proposed development stages are:

## Stage 1: Preprocessing design

- Select and justify input dimensions.
- Select normalization.
- Define tensor representation.
- Establish consistent train, validation, and inference transformations.
- Investigate whether augmentation is appropriate.
- Avoid applying random augmentation to validation or test images.

## Stage 2: Data loading

Implement PyTorch Dataset and DataLoader classes.

Use the existing train and validation manifests.

Verify:

- Image paths.
- Labels.
- Tensor dimensions.
- Batch shapes.
- Class distributions.
- Data loading reliability.

Keep test data separate.

## Stage 3: Baseline CNN

Build a relatively simple CNN.

Explain every component:

- Convolution.
- Activation.
- Pooling.
- Flattening or global pooling.
- Fully connected layers.
- Output layer.

Use a binary classification output and a mathematically compatible loss function.

A possible starting design is a compact CNN with a single output logit and `BCEWithLogitsLoss`, but the final architecture and loss must be justified.

## Stage 4: Training

Explain:

- Epochs.
- Batch size.
- Learning rate.
- Optimizer.
- Loss.
- Gradient calculation.
- Parameter updates.
- Training and validation loops.
- Checkpointing.
- Reproducibility.

Hardware is limited. Start with a small model and conservative batch sizes.

Do not assume CUDA or a dedicated GPU is available.

## Stage 5: Validation and tuning

Use validation data to investigate:

- Learning rate.
- Batch size.
- Architecture.
- Regularization.
- Augmentation.
- Overfitting.
- Underfitting.

Track training and validation loss and metrics.

Do not use the test set to make tuning decisions.

## Stage 6: Final test evaluation

Only after the model and evaluation protocol are finalized should the test set be evaluated.

Potential metrics:

- Accuracy.
- Precision.
- Recall.
- Specificity.
- F1 score.
- Confusion matrix.
- ROC-AUC.
- Precision-recall curve.

Discuss class-specific errors and the limitations of every metric.

Image-level metrics should be accompanied by an understanding of the patient-level grouping and the limitations of the split.

## Stage 7: Error analysis

Investigate:

- False positives.
- False negatives.
- Difficult examples.
- Image quality effects.
- Potential patient-level patterns.
- Label uncertainty.
- Model confidence and calibration.

Do not assume a confident prediction is a correct prediction.

## Stage 8: Explainability

Explore appropriate methods such as Grad-CAM.

Explain:

- What the visualization shows.
- What it does not prove.
- How to identify suspicious reliance on background or acquisition artifacts.
- Why visual explanations do not establish clinical correctness.

## Stage 9: Documentation and integration

Document:

- Model architecture.
- Hyperparameters.
- Software versions.
- Training results.
- Evaluation methodology.
- Limitations.
- Model files and checksums.
- Inference input requirements.

Backend integration should come after a research model and its limitations have been documented.

# 14. DOCUMENTATION REQUIREMENTS

Maintain a detailed technical research record.

Every major stage should contain:

1. Objective.
2. Background and rationale.
3. Methodology.
4. Tools and libraries.
5. Implementation.
6. Parameters and settings.
7. Results.
8. Evidence.
9. Interpretation.
10. Limitations.
11. Decisions.
12. Next steps.

Important documentation topics:

- Dataset provenance.
- Source archive integrity.
- Patient mapping reconciliation.
- Exact duplicate analysis.
- Near-duplicate screening.
- Visual screening findings.
- Image quality audit.
- Biological patient reconciliation.
- Patient-level split methodology.
- Dataset freeze.
- Image representation.
- Preprocessing.
- Model architecture.
- Training.
- Evaluation.
- Error analysis.
- Explainability.

The documentation should help the owner explain reliability decisions to technical and healthcare stakeholders.

Do not claim evidence that was never collected.

# 15. IMPORTANT RESEARCH LIMITATIONS

Always preserve these limitations in reports and presentations:

1. This dataset consists of cell-crop microscopy images, not whole-slide images.
2. The dataset labels have not received independent expert microscopy review within this project.
3. The 200 biological patient groups are based on mapping reconciliation, not independent verification against clinical records.
4. No exact duplicate file content was found, but this does not mean no visually similar or mislabeled images exist.
5. Near-duplicate screening was based on perceptual hashes and limited visual review.
6. Technical image decoding success does not prove biological validity.
7. Patient-level splitting reduces one form of data leakage but does not establish generalization to other hospitals.
8. No parasite-density estimation capability has been established.
9. No clinical diagnostic capability has been validated.
10. Dataset licensing and permissions must be reviewed before external redistribution or commercial use.

# 16. INSTRUCTIONS TO THE NEXT AI ASSISTANT

You are taking over an existing research project, not starting a new one.

Follow these instructions:

1. Read and understand this entire handover before suggesting changes.
2. Do not repeat completed curation work unnecessarily.
3. Do not overwrite frozen manifests or original images.
4. Inspect the current project files when possible before suggesting code changes.
5. Continue from image representation and preprocessing.
6. Remember that the owner is learning, so explain concepts and decisions rather than simply supplying code.
7. Proceed incrementally. Give a manageable code cell, wait for execution results, and interpret them before moving on.
8. Keep detailed technical documentation throughout.
9. Do not train a CNN until preprocessing and experimental design have been reviewed.
10. Do not expose the test set during tuning.
11. Account for limited hardware and RAM.
12. Do not assume the exact installed PyTorch or torchvision versions. Inspect them.
13. Maintain a clear distinction between research experimentation and clinical validation.
14. Do not invent missing evidence or project files.
15. Help the owner prepare to defend technical choices in interviews.

## FIRST TASK AFTER HANDOVER

Continue the existing notebook:

`notebooks/01_image_representation.ipynb`

The image currently under investigation is:

`C100P61ThinF_IMG_20150918_144104_cell_162.png`

Its observed properties are:

- PNG.
- RGB.
- 142 × 148 pixels.
- NumPy shape `(148, 142, 3)`.
- dtype `uint8`.
- Minimum value 0.
- Maximum value 232.
- Top-left pixel `[0, 0, 0]`.
- Center pixel `[210, 145, 153]`.
- Another sampled pixel `[216, 149, 158]`.

Start by briefly checking the owner's understanding of image shape, RGB values, and data types.

Then teach image normalization and resizing, using the actual image.

Do not jump into model training.

**The goal is to build a technically sound, reproducible research project that the owner understands deeply enough to explain and defend independently.**