@echo off
rem Double-click to start Relief Atlas in your browser.
rem Keep this window open while you use the app; close it to stop the app.
title Relief Atlas
cd /d "%~dp0app"

set "URL=http://localhost:5178/"

rem Already running (e.g. started from another window)? Just open the browser.
curl.exe -s -o NUL "%URL%" >NUL 2>&1
if not errorlevel 1 (
    echo Relief Atlas is already running. Opening %URL%
    start "" "%URL%"
    timeout /t 3 >NUL
    exit /b 0
)

where npm >NUL 2>&1
if errorlevel 1 (
    echo Node.js is not installed or not on PATH. Install it from https://nodejs.org/ and try again.
    pause
    exit /b 1
)

dir /s /b "%~dp0data\out\basemap.pmtiles" >NUL 2>&1
if errorlevel 1 (
    echo The map has not been built yet, so the app would be empty.
    echo Build one continent first, then start again. In a terminal in this folder:
    echo     uv sync
    echo     uv run python -m pipeline.build_all africa
    echo See README.md, step 3, for details.
    pause
    exit /b 1
)

if not exist "node_modules" (
    echo First run: installing app dependencies...
    call npm install
    if errorlevel 1 (
        echo npm install failed.
        pause
        exit /b 1
    )
)

echo Starting Relief Atlas at %URL%
echo Close this window to stop the app.
echo.
call npm run dev -- --open
pause
