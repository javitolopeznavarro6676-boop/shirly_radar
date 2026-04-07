@echo off
title SHIRLY_MOTOR_V7_ARRANQUE_TOTAL
color 0B
cls
echo ==================================================
echo           ARRANQUE MAESTRO SHIRLY V7.0
echo ==================================================
echo.
echo [1] CONFIGURANDO RUTA...
cd /d "%USERPROFILE%\Desktop\Shirly_Alertas_PC"
echo RUTA CARGADA: %CD%
echo.
echo [2] COMPROBANDO PYTHON...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    pause
    exit
)
echo PYTHON DETECTADO CORRECTAMENTE.
echo.
echo [3] LANZANDO MOTOR...
echo --------------------------------------------------
python shirly_alertas_pc_motor.py
echo --------------------------------------------------
if %errorlevel% neq 0 (
    echo.
    echo [ALERTA] El motor se ha detenido con errores.
    echo Revisa que el archivo 'shirly_alertas_pc_motor.py' este en esta carpeta.
)
echo.
echo SESION FINALIZADA.
pause