@echo off
setlocal
chcp 65001 >nul

cd /d "%~dp0"

echo ==================================================
echo   SETUP E SINCRONIZACAO DO AMBIENTE (UV)
echo ==================================================
echo.

where uv >nul 2>&1
if errorlevel 1 (
    echo [ERRO] O comando "uv" nao foi encontrado no PATH.
    goto :erro
)

if not exist "pyproject.toml" (
    echo [ERRO] Arquivo "pyproject.toml" nao encontrado nesta pasta.
    goto :erro
)

if not exist ".venv\" (
    echo [1/3] Ambiente ".venv" nao encontrado. Criando e instalando dependencias...
) else (
    echo [1/3] Atualizando ".venv" conforme pyproject.toml - inclusoes e exclusoes...
)

uv sync
if errorlevel 1 (
    echo [ERRO] Falha ao sincronizar o ambiente com "uv sync".
    goto :erro
)

echo.

if not exist "requirements.txt" (
    echo [2/3] Criando "requirements.txt" a partir do pyproject.toml...
) else (
    echo [2/3] Atualizando "requirements.txt" a partir do pyproject.toml...
)

uv export --no-hashes --no-dev --no-emit-project --format requirements-txt -o requirements.txt
if errorlevel 1 (
    echo [ERRO] Falha ao gerar o "requirements.txt".
    goto :erro
)

echo.

if exist ".git\" (
    echo [3/3] Instalando hooks do pre-commit no repositorio Git...
    uv run pre-commit install
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar os hooks do pre-commit.
        goto :erro
    )
) else (
    echo [3/3] Repositorio ".git" ainda nao inicializado.
    echo       Apos rodar "git init", execute novamente este .bat ou "uv run pre-commit install".
)

echo.
echo ==================================================
echo   CONCLUIDO COM SUCESSO!
echo   - Ambiente .venv sincronizado
echo   - requirements.txt pronto para GitHub/Streamlit
echo ==================================================
echo.
pause
exit /b 0

:erro
echo.
echo Processo interrompido com erro. Verifique a mensagem acima.
pause
exit /b 1