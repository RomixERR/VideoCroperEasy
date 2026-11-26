@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Video compressor (FFmpeg)

where ffmpeg >nul 2>&1
if errorlevel 1 goto no_ffmpeg

if "%~1"=="" goto usage
if not exist "%~f1" goto no_file
if exist "%~f1\" goto no_file

set "INPUT=%~f1"
set "BASE=%~dpn1"
echo.
echo Input: "%INPUT%"
echo.
echo Choose compression (H.264 MP4; audio is kept):
echo   1 - Light:      best picture,  original resolution, CRF 21
echo   2 - Balanced:   good picture,  original resolution, CRF 25
echo   3 - Strong:     smaller file,  original resolution, CRF 29
echo   4 - Maximum:    smaller file,  max 720p height,    CRF 32
echo   Q - Cancel
echo.
set "LEVEL="
set /p "LEVEL=Enter 1, 2, 3, 4 or Q: "
if /i "%LEVEL%"=="Q" exit /b 0
if "%LEVEL%"=="1" goto light
if "%LEVEL%"=="2" goto balanced
if "%LEVEL%"=="3" goto strong
if "%LEVEL%"=="4" goto maximum
echo Invalid selection.
goto failed

:light
set "CRF=21"
set "PRESET=medium"
set "AUDIO=128k"
set "FILTER="
goto convert

:balanced
set "CRF=25"
set "PRESET=medium"
set "AUDIO=128k"
set "FILTER="
goto convert

:strong
set "CRF=29"
set "PRESET=slow"
set "AUDIO=96k"
set "FILTER="
goto convert

:maximum
set "CRF=32"
set "PRESET=slow"
set "AUDIO=96k"
set "FILTER=scale=-2:min(720\,ih)"
goto convert

:convert
set "OUTPUT=%BASE%_compressed_%LEVEL%.mp4"
set /a NUMBER=2
:unique_name
if not exist "%OUTPUT%" goto start
set "OUTPUT=%BASE%_compressed_%LEVEL%_%NUMBER%.mp4"
set /a NUMBER+=1
goto unique_name

:start
echo.
echo Output: "%OUTPUT%"
echo Compressing... This can take a while.
echo.
if defined FILTER goto scaled
ffmpeg -hide_banner -stats -n -i "%INPUT%" -map 0:v:0 -map 0:a? -map_metadata 0 -c:v libx264 -preset %PRESET% -crf %CRF% -pix_fmt yuv420p -c:a aac -b:a %AUDIO% -movflags +faststart "%OUTPUT%"
goto finished

:scaled
ffmpeg -hide_banner -stats -n -i "%INPUT%" -map 0:v:0 -map 0:a? -map_metadata 0 -c:v libx264 -preset %PRESET% -crf %CRF% -vf "%FILTER%" -pix_fmt yuv420p -c:a aac -b:a %AUDIO% -movflags +faststart "%OUTPUT%"

:finished
if errorlevel 1 goto failed_conversion
echo.
echo Done: "%OUTPUT%"
goto end

:failed_conversion
echo.
echo FFmpeg failed. See its error message above.
if exist "%OUTPUT%" echo An incomplete output may exist: "%OUTPUT%"
goto failed

:usage
echo Drag one video file onto this .bat file, or run:
echo   "%~f0" "C:\path\to\video.mp4"
goto failed

:no_file
echo File not found: "%~1"
goto failed

:no_ffmpeg
echo FFmpeg was not found in PATH.
goto failed

:failed
pause
exit /b 1

:end
pause
exit /b 0
