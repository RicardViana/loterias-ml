@echo off
chcp 65001 >nul
cd /d "%~dp0.."

echo ==================================================
echo  Configurando ambiente - Loterias ML
echo ==================================================

echo.
echo [1/3] Sincronizando dependencias com uv...
uv sync
if errorlevel 1 goto :erro

echo.
echo [2/3] Exportando requirements.txt de producao...
uv run task export
if errorlevel 1 goto :erro

echo.
echo [3/3] Instalando hooks do pre-commit...
uv run pre-commit install
if errorlevel 1 goto :erro

echo.
echo Ambiente pronto!
goto :fim

:erro
echo.
echo [ERRO] Falha durante a configuracao do ambiente.
exit /b 1

:fim