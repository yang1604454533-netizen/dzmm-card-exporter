@echo off
setlocal
cd /d "%~dp0"
title DZMM Card Exporter

if not exist "%~dp0app.py" (
    echo [ERROR] app.py not found next to this script.
    echo If you downloaded ZIP, please EXTRACT the whole ZIP first,
    echo then run this file inside the extracted folder.
    echo.
    pause
    exit /b 1
)
if not exist "%~dp0requirements.txt" (
    echo [ERROR] requirements.txt not found next to this script.
    echo Please download and extract the FULL project ZIP, not a single file.
    echo.
    pause
    exit /b 1
)

rem Use py launcher first: it never points to the Microsoft Store python.exe stub.
set "PY_EXE="
set "PY_PRE="

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 (
    set "PY_EXE=py"
    set "PY_PRE=-3"
)

rem Fallback: find real python.exe on PATH, skipping WindowsApps store alias.
if not defined PY_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PY_EXE (
            echo %%P | findstr /i /c:"\WindowsApps\" >nul
            if errorlevel 1 (
                "%%P" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
                if not errorlevel 1 set "PY_EXE=%%P"
            )
        )
    )
)

if not defined PY_EXE (
    echo [ERROR] Python 3.10 or newer was not found on this PC.
    echo.
    echo 1. Open https://www.python.org/downloads/ and download Python.
    echo 2. Run the installer and TICK "Add python.exe to PATH" on the first page.
    echo 3. After installing, double-click this script again.
    echo.
    echo Tip: if Microsoft Store opens when you run python, close it and install from python.org.
    echo.
    pause
    exit /b 1
)

echo Using Python: %PY_EXE% %PY_PRE%

"%PY_EXE%" %PY_PRE% -c "import webview" >nul 2>nul
if errorlevel 1 (
    echo [SETUP] pywebview not found. Installing first run dependency, please wait...
    "%PY_EXE%" %PY_PRE% -m pip --version >nul 2>nul
    if errorlevel 1 (
        echo [SETUP] pip missing, running ensurepip...
        "%PY_EXE%" %PY_PRE% -m ensurepip --upgrade
    )
    "%PY_EXE%" %PY_PRE% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [SETUP] Default PyPI failed, retrying with Tsinghua mirror...
        "%PY_EXE%" %PY_PRE% -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    )
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install pywebview. Please check your network and try again.
        echo You can also run manually:
        echo     "%PY_EXE%" %PY_PRE% -m pip install pywebview
        echo.
        pause
        exit /b 1
    )
)

echo Starting DZMM Card Exporter...
"%PY_EXE%" %PY_PRE% app.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] app.py exited with an error - please check the messages above.
    echo To check your environment, run:
    echo     "%PY_EXE%" %PY_PRE% app.py --selftest
    echo.
    pause
)
endlocal
