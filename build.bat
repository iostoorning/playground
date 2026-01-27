@echo off
REM build.bat - locate Visual Studio developer tools, build gavno.cpp and run

setlocal ENABLEDELAYEDEXPANSION

set SRC=%~dp0gavno.cpp
set OUT=%~dp0gavno.exe

REM Try to find vswhere
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if exist "%VSWHERE%" (
  for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "INST=%%i"
)

if defined INST (
  echo Found Visual Studio at: %INST%
  if exist "%INST%\VC\Auxiliary\Build\vcvarsall.bat" (
    call "%INST%\VC\Auxiliary\Build\vcvarsall.bat" x64
  ) else if exist "%INST%\Common7\Tools\VsDevCmd.bat" (
    call "%INST%\Common7\Tools\VsDevCmd.bat"
  ) else (
    echo No vcvarsall or VsDevCmd found under %INST%
  )
)
REM Fallback: try common VS2022 path
if not defined INST (
  if exist "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" (
    call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" x64
  ) else if exist "%ProgramFiles(x86)%\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvarsall.bat" (
    call "%ProgramFiles(x86)%\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvarsall.bat" x64
  ) else (
    echo Could not automatically locate Visual Studio developer environment.
    echo Please run this script from a "Developer Command Prompt for VS" or install vswhere.
    echo Alternatively set the VSINSTALLDIR environment variable to your Visual Studio installation path.
    exit /b 1
  )
)

echo Building %SRC% ...
cl /EHsc /std:c++17 "%SRC%" /Fe:"%OUT%"
if %errorlevel% neq 0 (
  echo Build failed with exit code %errorlevel%.
  exit /b %errorlevel%
)

echo Running %OUT% ...
"%OUT%"

endlocal
