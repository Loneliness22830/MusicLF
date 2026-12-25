@echo off
chcp 65001 >nul
rem Збирає MusicLF.exe (окреме вікно програми). Запускати подвійним кліком у папці панелі.
rem Потрібен Python 3.10+ (python має бути в PATH). Займає кілька хвилин.
cd /d "%~dp0"

echo [1/4] Встановлюю залежності...
python -m pip install --upgrade pip || goto :fail
python -m pip install -r requirements.txt pyinstaller || goto :fail
set DESKTOP=0
python -m pip install -r requirements-desktop.txt && python -c "import webview, pystray" && set DESKTOP=1
if "%DESKTOP%"=="1" (
  echo Вікно програми: УВІМКНЕНО
) else (
  echo УВАГА: pywebview або pystray не встановились. Зберу версію, що відкриває панель у браузері.
)

echo [2/4] Створюю значок...
python -c "import launcher; launcher.make_icon(256).save('icon.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])" || goto :fail

echo [3/4] Збираю exe (це довго, не закривай вікно)...
set OPTS=--collect-all streamlit --copy-metadata streamlit --collect-all aiogram --copy-metadata aiogram --collect-all telethon --copy-metadata telethon --collect-all PIL --collect-all mutagen --collect-all hachoir --collect-all pydantic --collect-all pydantic_core --hidden-import pyaes --hidden-import rsa --hidden-import pyasn1
if "%DESKTOP%"=="1" (
  python -m PyInstaller --noconfirm --clean --onedir --noconsole --icon icon.ico --name MusicLF launcher.py %OPTS% --collect-all webview --collect-all clr_loader --collect-all pythonnet --hidden-import clr --hidden-import pystray._win32 || goto :fail
) else (
  python -m PyInstaller --noconfirm --clean --onedir --icon icon.ico --name MusicLF launcher.py %OPTS% || goto :fail
)

echo [4/4] Переношу exe в папку панелі...
xcopy /E /I /Y "dist\MusicLF" "." >nul || goto :fail
rmdir /S /Q build dist >nul 2>&1
del /Q MusicLF.spec >nul 2>&1

echo.
echo Готово! Запускай MusicLF.exe (він лежить у цій самій папці).
if "%DESKTOP%"=="1" echo Панель відкриється в окремому вікні. Закриття вікна ховає його в трей (біля годинника).
echo Файли panel.py, poster.py та інші .py лишаються на місці, їх, як і раніше, можна міняти.
echo Якщо вікно не відкривається: потрібен Microsoft Edge WebView2 Runtime (є у Windows 11 і в більшості Windows 10).
pause
exit /b 0

:fail
echo.
echo Збірка не вдалась. Скопіюй текст помилки вище й надішли його, виправимо.
pause
exit /b 1
