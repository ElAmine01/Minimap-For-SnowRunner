@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem ============================================================
rem  SnowMap installer
rem  - Uses tools\build_game_icons.exe (no Python required)
rem  - Falls back to Python 3.13 / 3.14 + build_game_icons.py
rem  - Pauses at the end when launched without arguments
rem    (double-click), so messages stay visible
rem ============================================================

for %%I in ("%~dp0.") do set "SM_SOURCE=%%~fI"
set "SM_SELF=%~nx0"
set "SM_INTERACTIVE="
if "%~1"=="" set "SM_INTERACTIVE=1"

call :main %*
set "SM_RESULT=%errorlevel%"

if defined SM_INTERACTIVE (
  echo.
  pause
)
exit /b %SM_RESULT%


rem ============================================================
:main
rem ============================================================
set "SM_NEEDS_LOADER="
set "SM_TARGET=%~1"
if not "%~2"=="" goto usage
if defined SM_TARGET goto resolve

echo 1. Steam default library
echo 2. Epic Games default library
echo 3. Enter the SnowRunner game folder or Sources\Bin
choice /C 123 /N /M "Select location: "
if errorlevel 4 exit /b 1
if errorlevel 3 goto custom
if errorlevel 2 goto epic
if not errorlevel 1 exit /b 1
set "SM_TARGET=%ProgramFiles(x86)%\Steam\steamapps\common\SnowRunner"
goto resolve

:epic
set "SM_TARGET=%ProgramFiles%\Epic Games\SnowRunner"
goto resolve

:custom
set /p "SM_TARGET=Folder: "
if not defined SM_TARGET goto usage
set "SM_TARGET=%SM_TARGET:"=%"

:resolve
if exist "%SM_TARGET%\Sources\Bin\SnowRunner.exe" set "SM_TARGET=%SM_TARGET%\Sources\Bin"
for %%I in ("%SM_TARGET%\.") do set "SM_TARGET=%%~fI"
if not exist "%SM_TARGET%\SnowRunner.exe" (
  echo Cannot find SnowRunner.exe in "%SM_TARGET%".
  echo If the game is installed in another library, choose option 3 and paste its folder.
  goto usage
)
if /I "%SM_TARGET%"=="%SM_SOURCE%" (
  echo Run the installer from a separate download folder.
  exit /b 1
)

rem --- Package check ---
for %%F in ("SnowMap.asi" "SnowMap\options.json" "SnowMap\blips.png" "dinput8.dll") do (
  if not exist "%SM_SOURCE%\%%~F" (
    echo Missing package file: %%~F
    echo Extract the whole archive to a normal folder, then run the installer again.
    exit /b 1
  )
)
if not exist "%SM_SOURCE%\tools\build_game_icons\build_game_icons.exe" (
  if not exist "%SM_SOURCE%\tools\build_game_icons.py" (
    echo Missing package file: tools\build_game_icons\build_game_icons.exe
    echo Extract the whole archive to a normal folder, then run the installer again.
    exit /b 1
  )
)

rem --- ASI loader detection ---
if not exist "%SM_TARGET%\dinput8.dll" goto alternativeLoader
fc /B "%SM_SOURCE%\dinput8.dll" "%SM_TARGET%\dinput8.dll" >nul
if not errorlevel 1 goto copyMod
set "SM_LOADER=%SM_TARGET%\dinput8.dll"
call :isUltimateLoader
if errorlevel 2 goto loaderError
if not errorlevel 1 goto copyMod
echo Existing dinput8.dll has unknown ASI support. It was kept.
echo Check whether it loads SnowMap.asi before installing the mod manually.
exit /b 1

:alternativeLoader
for %%F in (version.dll dsound.dll winmm.dll winhttp.dll dxgi.dll d3d11.dll d3d9.dll xinput1_3.dll xinput1_4.dll xinput9_1_0.dll bink2w64.dll binkw64.dll) do (
  if exist "%SM_TARGET%\%%F" (
    set "SM_LOADER=%SM_TARGET%\%%F"
    call :isUltimateLoader
    if errorlevel 2 goto loaderError
    if not errorlevel 1 goto copyMod
  )
)
set "SM_NEEDS_LOADER=1"

rem --- Install ---
:copyMod
call :prepareIcons || exit /b 1
if not exist "%SM_TARGET%\SnowMap\" (
  mkdir "%SM_TARGET%\SnowMap" || goto failed
)
if not exist "%SM_TARGET%\SnowMap\options.json" (
  copy /B /Y "%SM_SOURCE%\SnowMap\options.json" "%SM_TARGET%\SnowMap\options.json" >nul || goto failed
)
copy /B /Y "%SM_SOURCE%\SnowMap\blips.png" "%SM_TARGET%\SnowMap\blips.png" >nul || goto failed
copy /B /Y "%SM_SOURCE%\SnowMap.asi" "%SM_TARGET%\SnowMap.asi" >nul || goto failed
if defined SM_NEEDS_LOADER (
  copy /B /Y "%SM_SOURCE%\dinput8.dll" "%SM_TARGET%\dinput8.dll" >nul || goto failed
)
echo.
echo SnowMap installed in "%SM_TARGET%".
exit /b 0


rem ============================================================
:prepareIcons
rem ============================================================
set "SM_UI_PAK=%SM_TARGET%\..\..\preload\paks\client\gfx.pak"
for %%I in ("%SM_UI_PAK%") do set "SM_UI_PAK=%%~fI"
if not exist "%SM_UI_PAK%" (
  echo Cannot find the installed game UI archive "%SM_UI_PAK%".
  echo Verify the game files in Steam or Epic, then run the installer again.
  exit /b 1
)
echo Generating map icons from the installed game...

rem --- 1. Bundled executable: no Python required ---
if exist "%SM_SOURCE%\tools\build_game_icons\build_game_icons.exe" (
  "%SM_SOURCE%\tools\build_game_icons\build_game_icons.exe" --prepare "%SM_UI_PAK%" "%SM_TARGET%\SnowMap\cache"
  if errorlevel 1 goto iconsFailed
  exit /b 0
)

rem --- 2. Fallback: Python 3.14 / 3.13 through the py launcher ---
for %%V in (3.14 3.13) do (
  py -%%V -c "import sys" >nul 2>nul
  if not errorlevel 1 (
    py -%%V -I -B "%SM_SOURCE%\tools\build_game_icons.py" --prepare "%SM_UI_PAK%" "%SM_TARGET%\SnowMap\cache"
    if errorlevel 1 goto iconsFailed
    exit /b 0
  )
)

rem --- 3. Fallback: python on PATH ---
python -c "import sys; sys.exit(sys.version_info[:2] not in ((3,13),(3,14)))" >nul 2>nul
if errorlevel 1 (
  echo tools\build_game_icons\build_game_icons.exe is missing and Python 3.13 or 3.14 was not found.
  echo Download the full SnowMap package again.
  exit /b 1
)
python -I -B "%SM_SOURCE%\tools\build_game_icons.py" --prepare "%SM_UI_PAK%" "%SM_TARGET%\SnowMap\cache"
if errorlevel 1 goto iconsFailed
exit /b 0

:iconsFailed
echo Could not generate the map icons.
echo If your antivirus blocked build_game_icons.exe, allow it and run the installer again.
exit /b 1


rem ============================================================
:isUltimateLoader
rem ============================================================
powershell.exe -NoProfile -NonInteractive -Command "try { if ([Diagnostics.FileVersionInfo]::GetVersionInfo($env:SM_LOADER).FileDescription -eq 'Ultimate ASI Loader') { exit 0 }; exit 1 } catch { exit 2 }"
if errorlevel 2 exit /b 2
if errorlevel 1 exit /b 1
echo Keeping Ultimate ASI Loader: "%SM_LOADER%".
exit /b 0

:loaderError
echo Could not check "%SM_LOADER%". Installation stopped.
exit /b 1

:usage
echo Usage: "%SM_SELF%" "path to SnowRunner or Sources\Bin"
exit /b 1

:failed
echo Could not copy all SnowMap files. Close the game and check write access to "%SM_TARGET%".
echo You can also right-click the installer and choose "Run as administrator".
exit /b 1