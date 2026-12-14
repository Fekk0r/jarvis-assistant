# Jarvis local Windows doctor. It never installs packages or contacts a paid service.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
Write-Host "Jarvis local doctor"
python -c "import config; from core.runtime_health import snapshot, format_report; print(format_report(snapshot(config.DATA_DIR, config.OLLAMA_HOST)))"
python -m unittest discover -s tests -q
