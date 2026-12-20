@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "APP_ENV=.venv\launcher"
set "APP_PY=%APP_ENV%\Scripts\python.exe"
set "APP_STAMP=%APP_ENV%\requirements.installed.txt"

if exist "%APP_PY%" goto install
python -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if not errorlevel 1 goto path_python
if not exist ".venv\review\Scripts\python.exe" goto windows_launcher
".venv\review\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if errorlevel 1 goto windows_launcher
".venv\review\Scripts\python.exe" -m venv "%APP_ENV%"
goto created

:windows_launcher
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if errorlevel 1 (
    echo A API de Estoque precisa do Python 3.11 ou superior. Instale em python.org e tente novamente.
    goto failure
)
py -3 -m venv "%APP_ENV%"
goto created

:path_python
python -m venv "%APP_ENV%"

:created
if errorlevel 1 goto failure

:install
if not exist "%APP_STAMP%" goto install_dependencies
fc /b "requirements.txt" "%APP_STAMP%" >nul
if not errorlevel 1 goto run

:install_dependencies
echo Preparando dependencias da API de Estoque...
"%APP_PY%" -m pip --disable-pip-version-check install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failure
copy /y "requirements.txt" "%APP_STAMP%" >nul
if errorlevel 1 goto failure

:run
if /i "%~1"=="--check" goto check
if /i "%~1"=="--demo" goto demo
"%APP_PY%" -m inventory_api.launcher
if errorlevel 1 goto failure
popd
exit /b 0

:demo
"%APP_PY%" -m inventory_api.launcher --demo
if errorlevel 1 goto failure
popd
exit /b 0

:check
"%APP_PY%" -m inventory_api.launcher --check
set "APP_STATUS=%ERRORLEVEL%"
popd
exit /b %APP_STATUS%

:failure
echo A API de Estoque encontrou um erro ao iniciar. Confira a mensagem acima.
if /i not "%~1"=="--check" pause
popd
exit /b 1
