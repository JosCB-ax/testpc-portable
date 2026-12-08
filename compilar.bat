@echo off
chcp 65001 >nul
title Compilar TestPC Portable
cd /d "%~dp0"
echo.
echo  === Compilar TestPC Portable ===
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo  No se encuentra Python. Instalalo desde https://www.python.org/downloads/
  echo  y marca la casilla "Add Python to PATH". Despues vuelve a abrir este archivo.
  pause
  exit /b 1
)
echo  [1/2] Instalando lo necesario (solo tarda la primera vez)...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller==6.11.1
if errorlevel 1 goto error
echo.
echo  [2/2] Creando TestPC-Portable.exe...
python -m PyInstaller main.py --onefile --windowed --uac-admin --noconfirm --name TestPC-Portable --exclude-module tkinter --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml --collect-submodules reportlab.graphics.barcode
if errorlevel 1 goto error
echo.
echo  Listo. El programa esta en la carpeta "dist": dist\TestPC-Portable.exe
echo  Copialo a un pendrive y abrelo en cualquier PC.
explorer dist
pause
exit /b 0
:error
echo.
echo  Algo ha fallado. Haz una captura de esta ventana y enviasela a Claude.
pause
exit /b 1
