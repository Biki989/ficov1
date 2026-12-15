# FICO local development (Windows PowerShell)
# Usage: .\infra\scripts\dev.ps1 backend|frontend|worker|seed|tests|reset
param(
    [Parameter(Position = 0)]
    [ValidateSet("backend", "frontend", "worker", "seed", "tests", "reset", "help")]
    [string]$Command = "help"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSCommandPath))

switch ($Command) {
    "backend" {
        Set-Location (Join-Path $Root "services\api")
        if (-not (Test-Path "fico.db")) { python -m app.seed }
        python -m uvicorn app.main:app --port 8000 --reload
    }
    "frontend" {
        Set-Location (Join-Path $Root "apps\web")
        if (-not (Test-Path "node_modules")) { npm install }
        npm run dev
    }
    "worker" {
        Set-Location (Join-Path $Root "services\worker")
        python worker.py
    }
    "seed" {
        Set-Location (Join-Path $Root "services\api")
        python -m app.seed
    }
    "tests" {
        Set-Location $Root
        python -m pytest services/api/tests tests/statistical -q
    }
    "reset" {
        Set-Location (Join-Path $Root "services\api")
        if (Test-Path "fico.db") { Remove-Item fico.db }
        python -m app.seed
    }
    default {
        Write-Host "usage: .\infra\scripts\dev.ps1 backend|frontend|worker|seed|tests|reset"
    }
}
