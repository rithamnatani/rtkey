$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"

$env:PYTHONPATH = Join-Path $repoRoot "src"

if (Test-Path $venvPython) {
    & $venvPython -m unittest discover -s tests -v @args
    exit $LASTEXITCODE
}

$env:UV_CACHE_DIR = Join-Path $repoRoot ".uv-cache"
uv run --no-project python -m unittest discover -s tests -v @args
exit $LASTEXITCODE
