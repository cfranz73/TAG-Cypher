@echo off
cd /d "%~dp0"
if not exist tag_cypher.ico .venv\Scripts\python.exe make_icon.py
rem Refresh the background list: stages art\output_###.png into build_art and rebuilds the website's backgrounds
.venv\Scripts\python.exe build_assets.py
if errorlevel 1 (echo Could not prepare the background images. & pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --name TAGCypher --icon tag_cypher.ico --add-data "tag_cypher.ico;." --add-data "sounds;sounds" --add-data "build_art;art" tag_cypher.py
if errorlevel 1 (echo Build failed. & pause & exit /b 1)
echo.
echo Done: dist\TAGCypher.exe
echo Run make_shortcut.ps1 to add a desktop shortcut.
pause
