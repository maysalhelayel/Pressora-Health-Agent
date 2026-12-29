# Runtime and deployment

Both source environments use Windows Python 3.12.2. Pressora keeps Flet 0.28.3, SQLAlchemy 2.0.48, NumPy 2.2.6, SciPy 1.18.1, scikit-learn 1.6.1 and Pillow 13.0.0. Pillow was already installed and is now declared explicitly. The ECG environment has TensorFlow 2.19.1, Keras 3.10.0, NumPy 1.26.4, SciPy 1.17.1 and Pillow 13.0.0. The installed TensorFlow distribution requires NumPy >=1.26 and <2.2. Direct installation conflicts with Pressora's pin.

The implementation leaves the main interpreter intact. A dedicated interpreter runs the local worker with isolated mode and bytecode writes disabled. It first looks for .venv-ecg under Pressora and otherwise uses the existing sibling reproduction/.venv/Scripts/python.exe. On this machine the sibling environment was used. No training environment was copied, no scientific package was replaced and no external inference endpoint is required. Version checks enforce the verified TensorFlow and Keras versions. The deployed model and metadata belong to Pressora. The original model and research dataset are only needed for the separate parity exercise.

For a separate installation, create an isolated inference environment from the project root. The small inference requirements file omits notebooks, plotting and training tools. The clean installation procedure has not been independently exercised on a second machine.

```powershell
py -3.12 -m venv .venv-ecg
.\.venv-ecg\Scripts\python.exe -m pip install -r requirements-ecg.txt
.\.venv-ecg\Scripts\python.exe -m pip check
```

The optional browser launcher binds only to 127.0.0.1. Use the same computer to access http://127.0.0.1:8550. Flet sends the selected file to an expiring one-use destination on that process. It consumes the request in memory. The server rejects foreign origins, limits request size and disables access logging. The desktop entry point reads selected files directly. There is no supported remote phone upload path.

Native Android and iOS are unverified. This Windows subprocess design cannot be assumed to run in a packaged mobile application. A native deployment would need a supported on-device runtime, image decoder, platform file access, offline model packaging, resource testing and renewed tensor, score and label parity checks before release.
