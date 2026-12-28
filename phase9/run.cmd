@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.." || exit /b 1
set "PYTHONPATH="
set "PYTHONHOME="
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "PY=phase9\.venv-win\Scripts\python.exe"
set "LOCK=phase9\windows\requirements.txt"
set "MARKER=phase9\.venv-win\installed.txt"
if not exist "phase9\windows\requirements.txt" goto incomplete
if exist "%PY%" goto packages
echo Creating the Studio environment...
set "CHECK=import sys,sysconfig;sys.exit(0 if sys.version_info[:2]==(3,12) and sysconfig.get_platform()=='win-amd64' else 1)"
python -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto pythonpath
py -3.12 -c "%CHECK%" >nul 2>&1
if errorlevel 1 goto nopython
py -3.12 -m venv phase9\.venv-win || goto failed
goto packages
:pythonpath
python -m venv phase9\.venv-win || goto failed
:packages
if not exist "%MARKER%" goto install
fc /b "%LOCK%" "%MARKER%" >nul
if not errorlevel 1 goto ready
:install
echo Installing the Windows packages. Internet is required for this step.
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes -r "%LOCK%" || goto failed
"%PY%" -m pip check || goto failed
copy /y "%LOCK%" "%MARKER%" >nul || goto failed
:ready
if exist "phase6\reader.py" goto launch
"%PY%" -I phase9\windows\fetch_reader.py || goto incomplete
set "PYTHONPATH=%CD%\phase9\.runtime-win"
:launch
if /i "%~1"=="--test" goto tests
echo Starting Q-Recover Studio. Keep this window open. Press Ctrl+C to stop.
"%PY%" -m phase9.serve --open %*
if errorlevel 1 goto failed
exit /b 0
:tests
"%PY%" -m pytest -q -rs phase9\tests
exit /b %errorlevel%
:nopython
echo Install Python 3.12 for Windows x64 with pip and the Python launcher.
echo https://www.python.org/downloads/release/python-31210/
echo Then reopen run.cmd.
goto failed
:incomplete
echo Keep the folder name phase9. If GitHub is unavailable, extract the entire Q-Recover ZIP before starting phase9\run.cmd.
echo https://github.com/sudip-005/Q-Recover/archive/refs/heads/main.zip
:failed
echo See phase9\README.md for setup help. You can also open phase9\Q_Recover_Studio.html offline.
if not defined CI pause
exit /b 1
