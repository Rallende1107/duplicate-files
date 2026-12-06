@echo off
rem Abre una demo real de la interfaz.  Uso:  ver 0 | ver 1 | ver 3
rem   ver 1 --carpeta "G:\mis imagenes"     con una carpeta propia
rem   ver 1 --foto                          guarda capturas en demos\capturas
cd /d "%~dp0.."
".venv\Scripts\python.exe" demos\demo.py %*
if errorlevel 1 pause
