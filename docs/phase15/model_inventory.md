# Model inventory

Source directory relative to the Pressora project root

`../ECG model\reproduction`

Original research test directory relative to the Pressora project root

`../../github model\heart-disease-ecg-main\test_binary`

The source README describes a sibling data layout and optional ECG_DATA_DIR. The actual test set was located separately under github model. The inventory used the original training notebook, archive metadata and configuration, model_metadata.json, requirements.txt, installed package metadata, packages.log, experiment summaries, validation comparison, final_test_results.json and test_predictions.csv.

Only these two files were copied to pressora/assets/ecg.

| File | Bytes | SHA-256 of both copies |
|---|---:|---|
| final_ecg_model.keras | 23,683,292 | 99f152099a66aabdbeb36370def4c8c31f478f5ee1b2a188b1c9939ee89da334 |
| model_metadata.json | 443,858 | 3561d2a6ac146a11179f7bb59043b72f14da0eaf866e76971bd5db330039eb51 |

[Machine-readable comparison](model_hashes.json). The worker requires these pinned digests before loading. Archive metadata identifies Keras 3.10.0. The model has an RGB input followed immediately by the MobileNetV2 backbone, global average pooling, a 128-unit ReLU layer, 0.5 dropout and one sigmoid unit. The input is float32 with shape (None, 224, 224, 3) and the output is float32 with shape (None, 1). Verified total parameter count is 2,422,081.

The selected checkpoint was A2, epoch 19 of 20. The original export metadata reports exact checkpoint equivalence on 89 validation examples. That export check is distinct from the new independent 54-example test replay. No weights were trained or downloaded. No source environment, experimental model or training dataset was copied.
