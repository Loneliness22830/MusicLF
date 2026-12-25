@echo off
chcp 65001 >nul
rem Збирає MusicLF-PC.exe - окрему програму без браузера. Запускати подвійним кліком у папці програми.
rem Потрібен Python 3.10 або новіший. Усе зайве після збірки видаляється.
cd /d "%~dp0"
title Music L.F. - збірка програми

if not exist "native\main.py" (
  echo Не бачу папки native. Розпакуй весь MusicLF.zip у цю папку й запусти файл ще раз.
  goto :fail
)

set PY=python
%PY% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info < (3,16) else 1)" >nul 2>&1 && goto :havepy
set PY=py -3
%PY% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info < (3,16) else 1)" >nul 2>&1 && goto :havepy
echo Потрібен Python версії від 3.10 до 3.15. Постав його з python.org і познач "Add python.exe to PATH".
goto :fail

:havepy
echo [1/5] Готую чисте місце для збірки...
if exist pc_build rmdir /S /Q pc_build
%PY% -m venv pc_build\venv || goto :fail
set VPY=pc_build\venv\Scripts\python.exe

echo [2/5] Завантажую потрібне - близько 300 МБ, залежить від інтернету...
"%VPY%" -m pip install --disable-pip-version-check -q --upgrade pip
"%VPY%" -m pip install --disable-pip-version-check -r native\requirements.txt || goto :fail

echo [3/5] Збираю програму, це кілька хвилин...
"%VPY%" -m PyInstaller --noconfirm --clean --log-level WARN --distpath pc_build\dist --workpath pc_build\work native\build.spec || goto :fail

echo [4/5] Кладу програму в цю папку...
taskkill /IM MusicLF-PC.exe /F >nul 2>&1
if exist pc_files rmdir /S /Q pc_files
xcopy /E /I /Y /Q "pc_build\dist\MusicLF-PC" "." >nul || goto :fail

echo [5/5] Перевіряю, чи все на місці...
del /Q native_check.txt >nul 2>&1
start "" /wait "%~dp0MusicLF-PC.exe" --check
if not exist native_check.txt goto :badcheck
findstr /B /C:"OK" native_check.txt >nul || goto :badcheck
del /Q native_check.txt >nul 2>&1
rmdir /S /Q pc_build >nul 2>&1

echo.
echo ГОТОВО. Програма - MusicLF-PC.exe у цій самій папці.
echo Перед першим запуском закрий стару програму, також і біля годинника.
echo Для оновлень збирати ще раз не треба: досить замінювати файли.
echo.
pause
exit /b 0

:badcheck
echo.
echo Програма зібралась, але перевірка знайшла проблему:
if exist native_check.txt type native_check.txt
echo.
echo Надішли цей текст, виправимо. Стара програма працює, як і раніше.
pause
exit /b 1

:fail
echo.
echo Збірка не вдалась. Скопіюй текст помилки вище й надішли його. Стара програма працює, як і раніше.
pause
exit /b 1
