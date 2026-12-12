@echo off
cd /d "%~dp0"
if not exist models mkdir models
if not exist vendor mkdir vendor
if not exist vendor\EyeTrax git clone https://github.com/ck-zhang/EyeTrax.git vendor\EyeTrax || exit /b 1
git -C vendor\EyeTrax checkout 84e13a16af168ac7c383f7d50ec901cd6c0ad61d || exit /b 1
if not exist vendor\vosk-api git clone --depth 1 https://github.com/alphacep/vosk-api.git vendor\vosk-api || exit /b 1
if not exist .venv uv venv --python 3.12 || exit /b 1
uv pip install --python .venv\Scripts\python.exe --link-mode copy -r requirements.txt || exit /b 1
uv pip install --no-deps ./vendor/EyeTrax || exit /b 1
curl.exe -fsSL --retry 3 https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o models/face.task || exit /b 1
curl.exe -fsSL --retry 3 https://huggingface.co/linagora/linto-asr-ar-tn-0.1/resolve/main/sample.wav -o models/sample.wav || exit /b 1
if not exist models\tn.zip curl.exe -fsSL --retry 3 https://huggingface.co/linagora/linto-asr-ar-tn-0.1/resolve/main/vosk-model.zip -o models/tn.zip || exit /b 1
powershell -NoProfile -Command "if ((Get-FileHash models/tn.zip).Hash -ne '64e999b1bc27237e714ff6650fc7bd86d5ce10eb8d410c3495f46496da5d577d') {throw 'Invalid tn.zip. Rename it and rerun setup.'}" || exit /b 1
tar -xf models/tn.zip -C models || exit /b 1
call run.cmd check
