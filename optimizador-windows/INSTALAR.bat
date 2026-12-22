@echo off
setlocal
title Instalar Optimizer Pro
cd /d "%~dp0"

if not exist "optimizer.py" (
    echo No encuentro optimizer.py. Pon este archivo en la misma carpeta.
    goto :error
)

call :find_python
if not defined PY (
    echo Python no esta instalado. Lo instalo con winget...
    winget install --id Python.Python.3.12 -e --source winget --scope user --accept-package-agreements --accept-source-agreements
    call :find_python
)
if not defined PY (
    echo No se pudo instalar Python. Instalalo desde python.org y vuelve a abrir este archivo.
    goto :error
)
echo Python: %PY%

echo Instalando customtkinter...
"%PY%" -m pip install --upgrade customtkinter
if errorlevel 1 goto :error
"%PY%" -c "import tkinter, customtkinter"
if errorlevel 1 goto :error

echo Creando el acceso directo en el escritorio...
set "OPT_PY=%PY%"
set "OPT_DIR=%CD%"
powershell -NoProfile -Command "$w = $env:OPT_PY -replace 'python\.exe$','pythonw.exe'; if (-not (Test-Path -LiteralPath $w)) { $w = $env:OPT_PY }; $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Optimizer Pro.lnk')); $s.TargetPath = $w; $s.Arguments = [char]34 + (Join-Path $env:OPT_DIR 'optimizer.py') + [char]34; $s.WorkingDirectory = $env:OPT_DIR; $s.Save()"
if errorlevel 1 echo No se pudo crear el acceso directo. Puedes abrir optimizer.py directamente.

echo.
echo Listo. Abro Optimizer Pro: acepta el aviso de Windows.
"%PY%" "optimizer.py"
pause
exit /b 0

:error
echo.
echo La instalacion no ha terminado. Copia el texto de esta ventana y envialo.
pause
exit /b 1

:find_python
rem Se pregunta a cada comando su ruta real: el alias de la Tienda no responde y se descarta.
set "PY="
for %%C in ("py -3" "python") do if not defined PY call :try_python %%C
rem Recien instalado con winget, Python aun no esta en el PATH de esta ventana.
if not defined PY if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
exit /b 0

:try_python
for /f "delims=" %%P in ('%~1 -c "import sys; print(sys.executable if sys.version_info[:2] >= (3, 9) else str())" 2^>nul') do set "PY=%%P"
exit /b 0
