@echo off
chcp 65001 >nul
rem Збирає інсталятор MusicLF-Setup.exe у папці installer. Потрібні: MusicLF-PC.exe з pc_files (build_pc.bat) і Inno Setup 6.
cd /d "%~dp0"
title Music L.F. - збірка інсталятора
if not exist "MusicLF-PC.exe" (
  echo Не бачу MusicLF-PC.exe. Спершу збери програму: build_pc.bat
  goto :fail
)
if not exist "ffmpeg\ffmpeg.exe" call :getff ffmpeg
if not exist "ffmpeg\ffprobe.exe" call :getff ffprobe
if not exist "ffmpeg\ffmpeg.exe" goto :noff
if not exist "ffmpeg\ffprobe.exe" goto :noff

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Не знайдено Inno Setup 6. Постав його командою: winget install JRSoftware.InnoSetup
  echo або з https://jrsoftware.org/isdl.php, і запусти цей файл ще раз.
  goto :fail
)
echo Пакую, це кілька хвилин...
"%ISCC%" /Q installer.iss || goto :fail
echo.
echo ГОТОВО. Інсталятор: installer\MusicLF-Setup.exe
pause
exit /b 0

:getff
rem ffmpeg, який уже стоїть на цьому ПК
if not exist ffmpeg mkdir ffmpeg
for /f "delims=" %%F in ('where %1 2^>nul') do if not exist "ffmpeg\%1.exe" copy /Y "%%F" "ffmpeg\%1.exe" >nul
exit /b 0

:noff
echo Не знайдено ffmpeg.exe або ffprobe.exe. Постав його командою: winget install ffmpeg
echo і запусти цей файл ще раз.

:fail
echo.
echo Інсталятор не зібрався. Скопіюй текст вище й надішли його.
pause
exit /b 1
