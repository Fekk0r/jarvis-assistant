# Windows-local Jarvis launcher. The dashboard remains loopback-only by default.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python is required" }
python main.py
