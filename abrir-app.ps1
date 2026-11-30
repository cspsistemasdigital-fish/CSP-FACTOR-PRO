<#
.SYNOPSIS
  Abre o FACTOR PRO no navegador externo (Chrome), recompilando o SPA e
  reiniciando a API para garantir que as alterações mais recentes apareçam.

USO (na raiz do repositório):
  .\abrir-app.ps1

Opcionais:
  .\abrir-app.ps1 -SemBuild        # não roda npm run build
  .\abrir-app.ps1 -ManterServidor  # não reinicia uma API já em execução
#>
param(
    [switch]$SemBuild,
    [switch]$ManterServidor
)

$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$url = 'http://127.0.0.1:5000'
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$flask = Join-Path $backendDir '.venv\Scripts\flask.exe'
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'

if (-not (Test-Path $flask)) {
    throw "Flask nao encontrado em $flask. Crie o venv e instale requirements.txt antes."
}

# 1) Sempre recompila o SPA: o Flask serve frontend/dist.
if (-not $SemBuild) {
    Write-Host '>> Compilando frontend (npm run build)...' -ForegroundColor Cyan
    Push-Location $frontendDir
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Falha no build do frontend.' }
    }
    finally {
        Pop-Location
    }
}

# 2) Reinicia a API para carregar mudancas no backend (usamos --no-reload).
if (-not $ManterServidor) {
    $connections = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue
    if ($connections) {
        Write-Host '>> Encerrando API anterior na porta 5000...' -ForegroundColor Cyan
        $connections | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object {
            Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
        }
        for ($i = 0; $i -lt 20; $i++) {
            if (-not (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue)) { break }
            Start-Sleep -Milliseconds 250
        }
    }

    $logDir = Join-Path $backendDir 'instance'
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    Write-Host '>> Iniciando Flask na porta 5000...' -ForegroundColor Cyan
    Start-Process -FilePath $flask `
        -ArgumentList @('run', '--port', '5000', '--no-reload') `
        -WorkingDirectory $backendDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'flask-browser.log') `
        -RedirectStandardError (Join-Path $logDir 'flask-browser.err.log') `
        | Out-Null
}

# 3) Espera a API ficar saudavel antes de abrir a pagina.
$pronto = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "$url/api/health" -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) { $pronto = $true; break }
    }
    catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $pronto) {
    throw "API nao respondeu em $url. Veja backend/instance/flask-browser.err.log"
}

# 4) Abre o navegador externo.
if (Test-Path $chrome) {
    Start-Process -FilePath $chrome -ArgumentList @('--new-window', $url)
}
else {
    Start-Process $url
}

Write-Host ">> FACTOR PRO aberto no navegador: $url" -ForegroundColor Green
Write-Host '   Logs da API: backend/instance/flask-browser.log' -ForegroundColor DarkGray
