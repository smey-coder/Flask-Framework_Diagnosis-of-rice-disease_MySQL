# AI-Based Rice Disease Detection Using Images

## 1. Overview
This document describes the planned/in-development image-based rice disease detection feature. The proposed approach uses **DINOv2** for image feature extraction and a separate trained classifier for disease classification.

> Update the status below to `Implemented` only after the complete pipeline has been integrated and tested in the application.

**Current status:** Planned / In development — confirm current implementation.

## 2. Proposed technology
- Python
- PyTorch
- DINOv2 (`facebook/dinov2-base`, if this is the model actually selected)
- Scikit-learn classifier (for example, SVM or Logistic Regression)
- Joblib for classifier persistence, if used
- Flask integration
- MySQL for detection history, if implemented

## 3. Proposed workflow

```mermaid
flowchart TD
    A[User uploads rice leaf image] --> B[Validate file type and size]
    B --> C[Decode and preprocess image]
    C --> D[DINOv2 feature extraction]
    D --> E[Trained classifier]
    E --> F[Predicted class and model score]
    F --> G[Retrieve disease information]
    G --> H[Display result]
    H --> I[Save detection history if implemented]
```

## 4. Dataset
Document the real dataset used by the project:

| Item | Details |
|---|---|
| Dataset source | `ADD_DATASET_SOURCE` |
| Classes | `ADD_ACTUAL_CLASSES` |
| Total images | `ADD_VERIFIED_COUNT` |
| Training images | `ADD_COUNT` |
| Validation images | `ADD_COUNT` |
| Test images | `ADD_COUNT` |
| Labeling method | `ADD_METHOD` |
| License/usage rights | `ADD_LICENSE` |

Potential classes may include Healthy, Brown Spot, and Rice Blast, but list only classes represented in the actual trained model.

## 5. Preprocessing
Document the actual preprocessing used:
- Image decoding and validation
- Resize dimensions
- Color-channel handling
- Normalization values
- Data augmentation (training only, where appropriate)
- Handling of corrupted or unsupported files

Preprocessing at inference time must match the model's expected input.

## 6. Model architecture
Proposed pipeline:
1. Load the selected pretrained DINOv2 backbone.
2. Transform an image into the required tensor format.
3. Extract feature embeddings.
4. Pass embeddings to the trained classifier.
5. Map the classifier output to the model's class labels.

The classifier file name, such as `rice_model_v2.joblib`, is only an example unless that exact artifact is present in the repository.

## 7. Training and evaluation
Record:
- Train/validation/test split strategy
- Random seed
- Model and library versions
- Class balancing strategy
- Hyperparameters
- Evaluation metrics

Recommended metrics:
- Accuracy
- Precision
- Recall
- F1-score
- Confusion matrix
- Per-class performance

Avoid data leakage: images from the same original plant, field, or capture session should not be split across training and test sets when that would make evaluation unrealistically optimistic.

## 8. Prediction score vs Certainty Factor
The AI model's prediction score and the expert system's Certainty Factor are different quantities:
- AI score comes from the trained classifier and depends on the model and calibration.
- Expert CF comes from the rule-based knowledge and evidence-combination method.

Do not label either value as a medically/agronomically guaranteed probability. Do not combine them directly unless a validated fusion method has been designed and evaluated.

## 9. File and model security
- Allow only supported image formats.
- Enforce upload size limits.
- Generate safe server-side filenames.
- Do not trust the uploaded filename or MIME type alone.
- Store uploads outside public executable paths.
- Do not commit large model weights or private datasets without checking repository policy and licensing.
- Document model artifact storage and versioning.

## 10. Model card
| Field | Value |
|---|---|
| Model name | `ADD_MODEL_NAME` |
| Model version | `ADD_VERSION` |
| Backbone | `ADD_BACKBONE` |
| Classifier | `ADD_CLASSIFIER` |
| Dataset | `ADD_DATASET` |
| Intended use | Rice leaf image classification support |
| Limitations | Field conditions, image quality, class coverage, dataset bias |
| Last evaluation date | `YYYY-MM-DD` |

## 11. Limitations
Predictions may be affected by lighting, camera quality, leaf age, multiple diseases, nutrient deficiencies, pests, background objects, and differences between laboratory and field images. Provide an expert-review pathway where possible.
