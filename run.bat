@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
chcp 65001 >nul 2>&1
title SubRavan
color 0B

echo.
echo  SubRavan
echo  ========================================
echo  Casual Persian softsubs from any language
echo.

REM --- Virtual environment ---
if not exist ".venv\Scripts\python.exe" (
    echo  Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo  Failed to create .venv. Is Python installed and on PATH?
        pause
        exit /b 1
    )
    echo  Virtual environment ready.
) else (
    echo  Virtual environment found.
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo  Failed to activate .venv
    pause
    exit /b 1
)

REM --- Dependencies ---
echo  Installing / updating SubRavan...
pip install -e ".[dev]" -q
if errorlevel 1 (
    echo  Package install failed.
    pause
    exit /b 1
)
echo  Dependencies OK.

REM --- Env file ---
if not exist ".env" (
    if exist ".env.example" (
        echo  Creating .env from .env.example...
        copy /y ".env.example" ".env" >nul
        echo.
        echo  Please edit .env and set LLM_API_KEY before processing.
        echo  Opening tip: notepad .env
        pause
    ) else (
        echo  Missing .env and .env.example
        pause
        exit /b 1
    )
) else (
    echo  .env found.
)

REM --- Folders ---
if not exist "input" mkdir "input"
if not exist "output" mkdir "output"
echo  Folders ready: input\  output\
echo.
echo  ========================================
echo.

:menu
cls
echo.
echo  SubRavan
echo  ========================================
echo.
echo   1^) Process all projects
echo       Translate new subs / zips under input\*
echo.
echo   2^) Process all projects ^(verbose^)
echo.
echo   3^) Fix RTL on all outputs
echo       No AI call - rewrite existing .fa.ass only
echo.
echo   4^) List project folders in input\
echo.
echo   5^) Process ONE project folder
echo.
echo   0^) Exit
echo.
echo  ----------------------------------------
set "CHOICE="
set /p CHOICE="  Enter choice [0-5]: "

if "%CHOICE%"=="1" goto process
if "%CHOICE%"=="2" goto process_verbose
if "%CHOICE%"=="3" goto fix_rtl
if "%CHOICE%"=="4" goto list_projects
if "%CHOICE%"=="5" goto process_one
if "%CHOICE%"=="0" goto bye

echo.
echo  Invalid choice. Try again.
timeout /t 2 >nul
goto menu

:process
echo.
echo  Running: subravan process
echo  ----------------------------------------
subravan process
echo.
pause
goto menu

:process_verbose
echo.
echo  Running: subravan process -v
echo  ----------------------------------------
subravan process -v
echo.
pause
goto menu

:fix_rtl
echo.
echo  Running: subravan fix-rtl
echo  ----------------------------------------
subravan fix-rtl
echo.
pause
goto menu

:list_projects
echo.
echo  Project folders in input\
echo  ----------------------------------------
if not exist "input\" (
    echo  ^(input\ missing^)
) else (
    set "FOUND="
    for /d %%D in ("input\*") do (
        echo    - %%~nxD
        set "FOUND=1"
    )
    if not defined FOUND (
        echo  ^(none yet - create e.g. input\X-Men S02\^)
    )
)
echo  ----------------------------------------
echo.
pause
goto menu

:process_one
echo.
echo  Available projects
echo  ----------------------------------------
set "COUNT=0"
for /d %%D in ("input\*") do (
    set /a COUNT+=1
    set "PROJ!COUNT!=%%~nxD"
    echo    !COUNT!^) %%~nxD
)
if !COUNT!==0 (
    echo  No project folders in input\
    echo  Create e.g. input\X-Men S02\ and put .srt or .zip there.
    echo.
    pause
    goto menu
)
echo  ----------------------------------------
set "PICK="
set /p PICK="  Pick project number: "
if not defined PROJ%PICK% (
    echo  Invalid project number.
    pause
    goto menu
)
call set "NAME=%%PROJ%PICK%%%"
echo.
echo  Processing project: !NAME!
echo  ----------------------------------------

set "ARGS="
set "HAD=0"
for %%F in ("input\!NAME!\*.srt" "input\!NAME!\*.ass" "input\!NAME!\*.ssa" "input\!NAME!\*.vtt" "input\!NAME!\*.zip") do (
    if exist "%%~fF" (
        set "HAD=1"
        set ARGS=!ARGS! "%%~fF"
    )
)
if "!HAD!"=="0" (
    echo  No .srt / .ass / .vtt / .zip files in input\!NAME!\
) else (
    subravan process !ARGS!
)
echo.
pause
goto menu

:bye
echo.
echo  Bye.
echo.
endlocal
exit /b 0
