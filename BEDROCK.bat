@echo off
REM ---------------------------------------------------------------------------
REM BEDROCK - Biologically Effective Dose Research & Open Computation Kit
REM Double-click this file to open the graphical launcher on Windows.
REM ---------------------------------------------------------------------------
setlocal

cd /d "%~dp0"

REM The window opens without a console (pythonw): from an active virtual
REM environment, else the Python chosen in About (kept in .config\bedrock\python
REM in the home folder), else a .venv or venv here or one folder up, else the one
REM on the PATH. A problem at start-up is shown in a window and kept in
REM bedrockLauncher.log.
set "PYW="
set "CHOSEN="
set "CHOSENFILE=%USERPROFILE%\.config\bedrock\python"
if defined XDG_CONFIG_HOME set "CHOSENFILE=%XDG_CONFIG_HOME%\bedrock\python"
if exist "%CHOSENFILE%" chcp 65001 >nul
if exist "%CHOSENFILE%" set /p CHOSEN=<"%CHOSENFILE%"
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\pythonw.exe" set "PYW=%VIRTUAL_ENV%\Scripts\pythonw.exe"
if not defined PYW if defined CHOSEN for %%c in ("%CHOSEN%") do if exist "%%~dpcpythonw.exe" set "PYW=%%~dpcpythonw.exe"
for %%d in (.venv venv ..\.venv ..\venv) do if not defined PYW if exist "%%d\Scripts\pythonw.exe" set "PYW=%%d\Scripts\pythonw.exe"
if not defined PYW for /f "delims=" %%p in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%p"
REM By its full path: Python 3.14 warns about a virtual environment reached through ..
if defined PYW for %%c in ("%PYW%") do set "PYW=%%~fc"

if defined PYW (
    start "" "%PYW%" bedrockLauncher.py
    exit /b 0
)

REM No pythonw: the py launcher of the python.org installer, in this console.
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 bedrockLauncher.py
) else (
    python bedrockLauncher.py
)

if %errorlevel% neq 0 (
    echo.
    echo ---------------------------------------------------------------------
    echo BEDROCK could not start.
    echo.
    echo Check that Python 3.11 or newer is installed, from python.org, and
    echo that its packages are in place:
    echo.
    echo     pip install -r requirements.txt
    echo.
    echo ---------------------------------------------------------------------
    echo.
    pause
)

endlocal
