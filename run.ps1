$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Run setup.ps1 first to install the application dependencies."
}
& $python app.py
exit $LASTEXITCODE
