@echo off
setlocal
cd /d "%~dp0"

if defined PYTHON (
    set "PY=%PYTHON%"
) else (
    for %%V in (3.13 3.12 3.11) do (
        if not defined PY py -%%V -c "" >nul 2>&1 && set "PY=py -%%V"
    )
    if not defined PY (
        python -c "" >nul 2>&1 && (set "PY=python") || (
            echo init: Python not found; install Python 3.11-3.13 or set PYTHON 1>&2
            exit /b 1
        )
    )
)

%PY% -c "import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))"
if errorlevel 1 (
    echo init: Python 3.11-3.13 required; gensim has no wheel for newer versions 1>&2
    echo init: install one with: pymanager install 3.13 1>&2
    %PY% -V
    exit /b 1
)

if not exist .venv (
    echo Creating .venv
    %PY% -m venv .venv
    if errorlevel 1 exit /b 1
)

set "VENV_PY=.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo init: .venv has no Python interpreter; delete .venv and run again 1>&2
    exit /b 1
)

"%VENV_PY%" -m pip install --upgrade pip
if errorlevel 1 exit /b 1

rem PyPI only has CPU torch for Windows. With an NVIDIA GPU, install the CUDA build first;
rem TORCH_CUDA overrides the build (e.g. cu128) and TORCH_CUDA=cpu keeps the PyPI one.
set "TORCH_INDEX="
if not defined TORCH_CUDA nvidia-smi >nul 2>&1 && set "TORCH_CUDA=cu130"
if defined TORCH_CUDA if /i not "%TORCH_CUDA%"=="cpu" set "TORCH_INDEX=https://download.pytorch.org/whl/%TORCH_CUDA%"
if defined TORCH_INDEX "%VENV_PY%" -c "import sys, torch; sys.exit(torch.version.cuda is None)" >nul 2>&1 && set "TORCH_INDEX="
if defined TORCH_INDEX echo Installing CUDA torch from %TORCH_INDEX%
if defined TORCH_INDEX "%VENV_PY%" -m pip uninstall -y torch
if defined TORCH_INDEX "%VENV_PY%" -m pip install torch --index-url %TORCH_INDEX% || exit /b 1

"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist .env (
    copy .env.example .env >nul
    echo Created .env; set GITHUB_TOKEN in it before crawling.
)

for %%F in (config\*.toml.example) do (
    if not exist "config\%%~nF" (
        copy "%%F" "config\%%~nF" >nul
        echo Created config\%%~nF from its example.
    )
)

echo.
echo Setup complete. Next:
echo   %VENV_PY% -m crawler check
echo   %VENV_PY% -m crawler fill        (or: run --hours 2)
echo   %VENV_PY% -m sbs corpus all
echo   %VENV_PY% -m pytest
echo   %VENV_PY% -m jupyter lab notebooks/corpus_review.ipynb
endlocal
