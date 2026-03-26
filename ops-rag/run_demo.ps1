$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Project virtual environment was not found. Please create .venv first."
}

Push-Location $projectRoot
try {
    & $python -m streamlit run "app/ui/streamlit_app.py" `
        --server.headless true `
        --browser.gatherUsageStats false
}
finally {
    Pop-Location
}
