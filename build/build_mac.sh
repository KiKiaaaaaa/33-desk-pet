#!/bin/bash
# 在 macOS 上构建 33桌宠.app（需要 python3；会 pip 安装依赖）
set -e
cd "$(dirname "$0")/.."
python3 -m pip install --upgrade pillow pyobjc-framework-Cocoa pyobjc-framework-Quartz pyinstaller
python3 -m PyInstaller --noconfirm --clean --windowed \
  --name "33桌宠" \
  --icon assets/pet33.icns \
  --add-data "assets:assets" \
  --osx-bundle-identifier com.workbuddy.pet33 \
  pet_mac.py
echo "构建完成：dist/33桌宠.app"
