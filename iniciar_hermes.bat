@echo off
rem Compila o frontend (se ainda não houver dist) e abre a janela do HERMES (que sobe o servidor na porta 8790).
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
    pushd frontend
    call npm install
    call npm run build
    popd
)
uv run hermes-janela
