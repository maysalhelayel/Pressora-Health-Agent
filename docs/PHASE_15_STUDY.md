# Phase 15 study — Independent ECG image classification

## Research objective

Can Pressora provide the original image classifier as a local research tool while preserving the intelligent agent's evidence and decisions? The experiment separates two questions. Agreement with the original model measures implementation fidelity. Agreement with the dataset labels measures classification performance on one internal split. The former reached 54/54. The latter reached 46/54.

## Model and training

The [artifact inventory](phase15/model_inventory.md) records the two deployed files, exact paths and [matching SHA-256 digests](phase15/model_hashes.json). The original model was inspected and used without retraining. MobileNetV2 uses inverted residual blocks, depthwise spatial convolution and linear bottlenecks. The original project initialized the backbone with ImageNet weights, width multiplier 1.0 and no ImageNet classification head. Global average pooling reduces each final feature map to a mean. A 128-unit ReLU layer, dropout of 0.5 and one sigmoid output form the binary head. Dropout is inactive at inference.

The project used 348 training images, 89 validation images and 54 test images. Experiments A and B compared unweighted and class-weighted training, followed by A2 and B2 fine-tuning. The initial Adam learning rate was 0.0001. Fine-tuning started at block_14_expand with batch normalization frozen, Adam at 0.00001, batch size 32 and seed 42. Binary cross-entropy was minimized. Early stopping monitored validation loss with patience five and restored the best weights. The project selected unweighted A2 at epoch 19 using validation macro F1, sensitivity, false negatives and loss before test evaluation. Its validation macro F1 was 93.28%. The model contains 2,422,081 parameters, including 1,674,817 trainable during fine-tuning.

For label y in {0,1} and logit z, the sigmoid score is σ(z) = 1 / (1 + exp(−z)). Binary cross-entropy is −[y log σ(z) + (1−y) log(1−σ(z))]. The notebook used **score > 0.5** for index 1 (Abnormal). The tie belongs to index 0 (Normal). The integration preserves that rule. No threshold search or clinical calibration was performed.

## Integration

The [inference pipeline](phase15/inference_pipeline.md) follows notebook cells 134–138. JPEG bytes become three RGB channels through the accurate integer DCT decoder. TensorFlow casts to float32, resizes directly with antialiased bilinear interpolation and applies MobileNetV2 scaling once. The final shape is 1 × 224 × 224 × 3. There is no embedded pixel normalization. The UI thumbnail is independent of model input. PNG decoding is an additional supported path with synthetic tensor tests.

A local interpreter isolates incompatible NumPy versions. [Dependency review and installation](phase15/dependency_review.md) describes the verified runtimes and local web launcher. Pressora starts the worker on first analysis. A shared model is reused serially. The screen dispatches work outside the UI loop and rejects obsolete results. Each authenticated screen owns its image and result. [Isolation tests](phase15/isolation_review.md) cover database state, memory, model findings, symbolic decisions, prompts, reminders, targets, reports and robot state on success and failure. ECG scores never enter the agent. No combined conclusion is generated. Schema 8, Isolation Forest 6.0, invitation policy 13.0 and the existing safety release are unchanged.

## Reproduction and scientific limits

The [case-level verification](phase15/prediction_parity.json) compares the original saved scores, rerun original and deployed predictions for the same files. All 54 input tensors were exactly equal. All class indices and labels matched. Maximum absolute difference from either reference was 0.000002772, below the prespecified 0.00001 tolerance. The closest available example, T044, scored 0.51609176 in Pressora. Both implementations classified it Abnormal despite the Normal dataset label. Synthetic boundary tests cover equality and both sides of the cutoff.

| Actual dataset label | Predicted Normal | Predicted Abnormal | Total |
|---|---:|---:|---:|
| Normal | 9 | 6 | 15 |
| Abnormal | 2 | 37 | 39 |
| Total | 11 | 43 | 54 |

Accuracy was 46/54 = 85.19%. Sensitivity was 37/39 = 94.87%. Specificity was 9/15 = 60.00%. Class F1 values were 69.23% and 90.24%, giving macro F1 of 79.74%. The confusion matrix matches the original final_test_results.json. Six of fifteen Normal examples received the Abnormal label. Two of thirty-nine Abnormal examples received the Normal label. A correct integration reproduces those mistakes too.

The evaluation was internal and image-level. Independence of patients across splits and complete provenance remain unverified. The limited sample and class imbalance constrain generalization. Acquisition devices, paper layout, scanning quality, compression, orientation and unrelated pictures can affect scores. The two-class network lacks a verified out-of-distribution rejection mechanism. File validation establishes decodability only. The score is uncalibrated. Neither class proves health, identifies a disease or indicates an emergency. There is no clinical validation or live signal analysis.

### Grad-CAM decision

The notebook probes Conv_1, computes a signed pre-sigmoid objective (2 × predicted class − 1) × z and weights feature maps by spatially averaged gradients. It applies ReLU and resizes the resulting 7 × 7 map to 256 × 256. This exploratory analysis uses a selected checkpoint and fixed research layout. The integration did not independently validate overlay alignment across arbitrary user image shapes and preprocessing paths. Grad-CAM was therefore omitted from the interface. A sensitivity map would not establish a medically significant region.

## Performance and responsiveness

[Measured data](phase15/performance.json) came from Windows 11 build 26300 on Intel64 Family 6 Model 154, Python 3.12.2. The final 54-image run recorded 14.50 seconds for worker imports, asset verification and loading. First preprocessing took 109.8 ms, first model execution 1,218.3 ms and first end-to-end processing 16.19 seconds. The following 53 images had median preprocessing 6.05 ms, model execution 344.50 ms and total 359.97 ms. Total includes reading, preview validation and interprocess transfer. It excludes user interaction and rendering. Worker peak working set was about 450 MiB, with a verifier parent peak around 76 MiB. A previous run had a 189 ms warm median. Competing workloads and CPU scheduling affect these observations.

A fresh import of pressora.app took 1.95 seconds with neither TensorFlow, Keras nor the ECG classifier loaded. The import test establishes lazy loading. No matched pre-integration startup timing was recorded. A synthetic measurement save took 42.27 ms before and 46.86 ms during worker startup and completed before inference returned. These are single observations without a frame-rate or latency guarantee.

## Verification and visuals

The pre-change baseline passed 660 tests in 141.49 seconds. The [final suite](phase15/test_results.txt) passed 698 tests in 144.32 seconds, including 38 new ECG tests. Both environments passed pip check. One Starlette test-client deprecation warning concerned the AnyIO BlockingPortal alias. The [integration matrix](phase15/integration_scenarios.json) contains 42 checks, including grouped assertions and browser observations. The [synthetic agent reruns](phase15/synthetic.json) passed reasoning 18/18, dialogue 29/29, proactive 34/34, reports 30/30, safety 22/22, integration 44/44, numerical references 11/11 and management 64/64. Pattern and anomaly demos returned 10 and 8 examples with successful exits. Both performance modules completed five dataset sizes. The isolated Phase 12A baseline, development, held-out, performance and charts stages completed and produced a byte-identical selected configuration.

The running Flet app used an isolated synthetic profile. Headless Chrome exercised a real file input and local in-memory PUT for the synthetic PNG. The harness fed permitted research image bytes through the same validation and analysis callback for the result screens. The captured result views omit the research images and filenames. Additional controller callbacks exercised cancellation, error handling and navigation.

[Navigation](phase15/screenshots/navigation.png) · [Upload](phase15/screenshots/upload.png) · [Preview](phase15/screenshots/preview.png) · [Processing](phase15/screenshots/processing.png) · [Normal](phase15/screenshots/normal.png) · [Abnormal](phase15/screenshots/abnormal.png) · [Error](phase15/screenshots/error.png) · [Disclaimer](phase15/screenshots/disclaimer.png) · [Large type](phase15/screenshots/large.png) · [Double type](phase15/screenshots/double.png) · [Desktop](phase15/screenshots/desktop.png)

Browser widths included 390 and 320 pixels and a 1280-pixel desktop. The dark captures used reduced motion. The vertically scrolling region supports larger text, with the companion inside the scroll area at 200%. No horizontal overflow was observed in the inspected captures. Screen-reader navigation, physical mobile devices and the native OS picker were not independently tested.

## Defense questions

**Why keep the classifier independent?** A target comparison, a statistical finding and an image classifier answer different questions. No validated rule combines their evidence. Separation also protects patient records and keeps measurement workflows available if TensorFlow fails.

**What establishes fidelity?** Equal file digests, input tensors, threshold behavior and all class labels, plus a numerical bound on raw scores. Accuracy alone could hide compensating disagreements.

**Why use a worker?** TensorFlow's NumPy dependency conflicts with Pressora. An isolated interpreter also allows expensive loading to be deferred.

**Why can a plausible score be unreliable?** The network maps any accepted pixels into one of two classes. It cannot establish ECG authenticity, clinical validity or calibration.

**What happens on logout?** The current selection and result are released, the picker is removed and late responses fail the screen identity check. Native computations can finish in the background. No forensic memory-erasure guarantee is made.

## Files and commands

New files include pressora/ecg/{__init__,images,classifier,worker,uploads,verify}.py, pressora/ui/ecg.py, pressora/local_web.py, requirements-ecg.txt, tests/test_ecg.py, the two assets in pressora/assets/ecg, this study and docs/phase15. Existing changes include pressora/ui/application.py, pressora/ui/home_screens.py, requirements.txt, .gitignore and README.md.

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.local_web
.\.venv\Scripts\python.exe -m pressora.ecg.verify
.\.venv\Scripts\python.exe -m pytest -q tests/test_ecg.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
& '..\ECG model\reproduction\.venv\Scripts\python.exe' -B -m pip check
```

Choose one launcher at a time. The parity command needs the original project and private research split. The worker tests require the compatible local inference environment.
