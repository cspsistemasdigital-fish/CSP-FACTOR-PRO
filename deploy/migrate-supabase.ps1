$ErrorActionPreference = "Stop"

$connectionTemplate = $env:DATABASE_URL
if ([string]::IsNullOrWhiteSpace($connectionTemplate)) {
    $connectionTemplate = "postgresql://postgres:[YOUR-DATABASE-PASSWORD]@db.vfvodgyiupybsxayhcui.supabase.co:5432/postgres?sslmode=require"
}

if ($connectionTemplate.Contains("[YOUR-DATABASE-PASSWORD]")) {
    $securePassword = Read-Host "Digite a senha do banco Supabase (a entrada ficará oculta)" -AsSecureString
    $databasePassword = [System.Net.NetworkCredential]::new("", $securePassword).Password
    if ([string]::IsNullOrWhiteSpace($databasePassword)) {
        $securePassword.Dispose()
        throw "A senha do banco não pode ficar vazia."
    }
    $encodedPassword = [Uri]::EscapeDataString($databasePassword)
    $connectionTemplate = $connectionTemplate.Replace("[YOUR-DATABASE-PASSWORD]", $encodedPassword)
    $securePassword.Dispose()
    $databasePassword = $null
}

if ($connectionTemplate -notmatch '^postgresql(\+psycopg2)?://') {
    throw "DATABASE_URL inválida. Use a connection string PostgreSQL copiada em Supabase > Connect; a chave sb_publishable_... não é uma URL de banco."
}
if ($connectionTemplate -match '://\.\.\.' -or $connectionTemplate.Contains("[YOUR-DATABASE-PASSWORD]")) {
    throw "DATABASE_URL ainda contém '...'. Substitua pelos dados reais de conexão do Supabase."
}
if ($connectionTemplate.StartsWith("postgresql://")) {
    $connectionTemplate = $connectionTemplate.Replace("postgresql://", "postgresql+psycopg2://")
}
$env:DATABASE_URL = $connectionTemplate

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$python = Join-Path $backendDir ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Ambiente Python não encontrado em $python. Instale as dependências do backend primeiro."
}

# The migration folder is relative to the backend working directory. Development
# config is used locally so SMTP secrets are not needed just to apply migrations.
$env:FLASK_ENV = "development"
Push-Location $backendDir
try {
    & $python -m flask --app wsgi:app db upgrade
    if ($LASTEXITCODE -ne 0) {
        throw "A migração do Supabase falhou. Confira DATABASE_URL e o log acima."
    }

    & $python -m flask --app wsgi:app db current
    if ($LASTEXITCODE -ne 0) {
        throw "Não foi possível conferir a revisão atual das migrações."
    }
}
finally {
    Pop-Location
}
