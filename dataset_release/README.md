# Parkinson's Drawings: Augmented Spiral and Wave Split

This is the exact, pre-split and pre-augmented image set used to train and evaluate the two
EfficientNet-B0 specialists (spiral and wave) in:

> M. Jadhav, B. Sonawane and S. Radke, "EfficientNet-B0 Specialists with Test-Time Augmentation
> and Grad-CAM for Interpretable Parkinson's Disease Screening from Spiral and Wave Drawings."

## Source

The images are derived from the public **Parkinson's Drawings** dataset curated by Adriano de
Oliveira Andrade and João Paulo Folado (NIATS, Federal University of Uberlândia), distributed on
Kaggle: https://www.kaggle.com/datasets/kmader/parkinsons-drawings

The original drawings were augmented offline (rotations, shifts, flips and small zooms) and split
into fixed training, validation and testing partitions for each drawing type and class. Please
also cite the original dataset and respect its terms of use.

## Contents

```
augmented_hw_dataset/
  spiral/{training,validation,testing}/{healthy,parkinson}/*.png
  wave/{training,validation,testing}/{healthy,parkinson}/*.png
manifest.csv   one row per image: path, drawing_type, split, label, label_id, original_drawing_id
```

| Drawing | Split      | Healthy | Parkinson's | Total |
|---------|------------|--------:|------------:|------:|
| Spiral  | Training   | 144     | 144         | 288   |
| Spiral  | Validation | 36      | 36          | 72    |
| Spiral  | Testing    | 75      | 75          | 150   |
| Wave    | Training   | 144     | 144         | 288   |
| Wave    | Validation | 36      | 36          | 72    |
| Wave    | Testing    | 75      | 75          | 150   |
| **Total** |          | **510** | **510**     | **1,020** |

Labels: `healthy` = 0, `parkinson` = 1.

## Notes on the split

- File names keep the identifier of the original drawing (for example `aug_0_V01HE02.png` comes
  from original drawing `V01HE02`). The `original_drawing_id` column of `manifest.csv` records it.
- Per drawing type, the training split contains 72 original drawings (4 augmented copies each),
  the validation split 48 originals and the test split 30 originals (15 per class, 5 copies each).
- No test original appears in the training or validation splits. All validation originals also
  occur in the training split as other augmented copies, so validation accuracy is optimistic;
  report results on the test split.

## Reported results on the test split (4-view test-time augmentation)

| Model    | Accuracy | Precision | Recall | F1    | ROC-AUC |
|----------|---------:|----------:|-------:|------:|--------:|
| Spiral   | 0.827    | 0.818     | 0.840  | 0.829 | 0.891   |
| Wave     | 0.900    | 0.905     | 0.893  | 0.899 | 0.969   |
| Combined | 0.863    | 0.861     | 0.867  | 0.864 | 0.930   |
