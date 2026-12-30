@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
python -m pip install --upgrade pillow pyinstaller

REM 1) 安装包用：--onedir（目录版）。启动时不再把 ~150MB 素材解压到临时目录，
REM    双击即可秒开；之前用 --onefile 导致首次启动要解压一两分钟，看起来像"卡在桌面"。
python -m PyInstaller --noconfirm --clean --windowed --onedir ^
  --name "33pet" ^
  --icon "assets\pet33.ico" ^
  --add-data "assets;assets" ^
  pet_win.py

REM 2) 绿色单文件版（供直接下载，体积大、启动稍慢，但免安装）
python -m PyInstaller --noconfirm --windowed --onefile ^
  --name "33pet" ^
  --icon "assets\pet33.ico" ^
  --add-data "assets;assets" ^
  --distpath "dist\portable" ^
  pet_win.py

echo.
echo 构建完成：
echo   安装包用目录版：dist\33pet\33pet.exe
echo   绿色单文件版  ：dist\portable\33pet.exe
echo 如需安装包：安装 Inno Setup 6 后执行  ISCC.exe build\installer.iss
pause
