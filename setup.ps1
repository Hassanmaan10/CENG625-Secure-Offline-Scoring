$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path -LiteralPath ".\.venv\Scripts\python.exe")) {
    $candidate = Join-Path $env:USERPROFILE "AppData\Local\Programs\Python\Python312\python.exe"
    if (Test-Path -LiteralPath $candidate) {
        & $candidate -m venv .venv
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -m venv .venv
    } else {
        & python -m venv .venv
    }
    if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment. Install Python 3.12 with Tcl/Tk." }
}
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Check your internet connection and try again." }
& $python -c "import tkinter, cryptography; print('Python environment ready.')"
if ($LASTEXITCODE -ne 0) { throw "Python is missing Tcl/Tk or cryptography." }
