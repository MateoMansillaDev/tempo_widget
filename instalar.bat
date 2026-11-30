@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  === Instalando lo necesario para el widget ===
echo.
python -m pip install --upgrade customtkinter psutil pillow pystray
if errorlevel 1 (
  echo.
  echo  No se pudo instalar. Revisa que Python este instalado con "Add Python to PATH".
  pause
  exit /b
)
echo.
echo  Creando acceso directo en el escritorio...
powershell -NoProfile -Command "$p=(Get-Command pythonw -EA 0).Source; if(-not $p){$p=(Get-Command pyw -EA 0).Source}; $q=[char]34; $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Widget.lnk'); $s.TargetPath=$p; $s.Arguments=$q+'%~dp0widget.pyw'+$q; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo.
set /p INICIO= Queres que el widget se abra solo al prender la PC? (s/n): 
if /i "%INICIO%"=="s" (
  powershell -NoProfile -Command "$p=(Get-Command pythonw -EA 0).Source; if(-not $p){$p=(Get-Command pyw -EA 0).Source}; $q=[char]34; $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Startup')+'\Widget.lnk'); $s.TargetPath=$p; $s.Arguments=$q+'%~dp0widget.pyw'+$q; $s.WorkingDirectory='%~dp0'; $s.Save()"
  echo  Listo, se va a abrir con Windows.
)
echo.
echo  Todo listo. Abriendo el widget...
start "" "%~dp0widget.pyw"
timeout /t 3 >nul
