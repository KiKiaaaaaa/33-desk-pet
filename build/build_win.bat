@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
python -m pip install --upgrade pillow pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --onefile ^
  --name "33pet" ^
  --icon "assets\pet33.ico" ^
  --add-data "assets;assets" ^
  pet_win.py
echo.
echo 构建完成：dist\33pet.exe
echo 如需安装包：安装 Inno Setup 6 后执行  ISCC.exe build\installer.iss
pause
