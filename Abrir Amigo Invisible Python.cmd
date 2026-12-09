@echo off
setlocal
set "AMIGO_PYTHON="
set "AMIGO_PY_ARGS="
for /f "delims=" %%I in ('where.exe node.exe 2^>nul') do (
  if not defined AMIGO_PYTHON if exist "%%~dpI..\..\python\python.exe" set "AMIGO_PYTHON=%%~dpI..\..\python\python.exe"
)
if not defined AMIGO_PYTHON (
  set "AMIGO_RUNTIME=%ProgramFiles%\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1201-1055-0_26.1201.1055.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe"
  call :bundled
)
if not defined AMIGO_PYTHON (
  py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
  if not errorlevel 1 (
    set "AMIGO_PYTHON=py"
    set "AMIGO_PY_ARGS=-3"
  )
)
if not defined AMIGO_PYTHON (
  python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
  if not errorlevel 1 set "AMIGO_PYTHON=python"
)
if not defined AMIGO_PYTHON (
  echo No se encontro Python 3.10 o posterior. Consulta README-Python.md.
  pause
  exit /b 1
)
if not defined ENVIAR_CORREOS set "ENVIAR_CORREOS=0"
set "AMIGO_OPEN=--abrir"
if /i "%~1"=="--sin-navegador" set "AMIGO_OPEN="
"%AMIGO_PYTHON%" %AMIGO_PY_ARGS% -B "%~dp0servidor.py" %AMIGO_OPEN%
set "AMIGO_STATUS=%errorlevel%"
if not "%AMIGO_STATUS%"=="0" pause
exit /b %AMIGO_STATUS%

:bundled
if exist "%AMIGO_RUNTIME%" set "AMIGO_PYTHON=%AMIGO_RUNTIME%"
exit /b 0
