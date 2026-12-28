$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Run setup.ps1 first."
}
& $python -c "import importlib.util,sys; sys.exit(0 if importlib.util.find_spec('pytest') else 1)"
if ($LASTEXITCODE -eq 0) {
    & $python -m pytest -q
} else {
    Write-Host "pytest is not installed; running the same unittest-compatible test cases."
    & $python -m unittest discover -s tests -v
}
exit $LASTEXITCODE
