param([switch]$IntegrationOnly)

$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$names = @('SUPABASE_TEST_DATABASE_URL', 'SUPABASE_TEST_URL', 'SUPABASE_TEST_PUBLISHABLE_KEY', 'SUPABASE_TEST_SECRET_KEY', 'PHASE7_ML_REPORT', 'LOCAL_WORKFLOW_CAPTURE_DIR')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

function Invoke-LocalCheck {
    param([string]$Label, [scriptblock]$Command)
    Write-Host "Validando $Label..."
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Falló $Label" }
}

Push-Location $repositoryRoot
try {
    # Capture status internally: it includes local keys and must not be logged.
    # Windows PowerShell treats informational native stderr as a terminating error.
    $statusPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $statusJson = npx.cmd --yes supabase status -o json 2>$null
        $statusExitCode = $LASTEXITCODE
    }
    finally { $ErrorActionPreference = $statusPreference }
    if ($statusExitCode -ne 0) {
        throw 'Inicia Supabase local antes de validar. No se ejecuta db reset automáticamente.'
    }
    try { $localStatus = $statusJson | ConvertFrom-Json }
    catch { throw 'No se pudo leer el estado de Supabase local.' }
    if (-not $localStatus.DB_URL -or -not $localStatus.API_URL) {
        throw 'Inicia Supabase local antes de validar. No se ejecuta db reset automáticamente.'
    }
    foreach ($url in @($localStatus.DB_URL, $localStatus.API_URL)) {
        if (([Uri]$url).Host -notin @('localhost', '127.0.0.1', '[::1]', '::1')) {
            throw 'Solo se permite una base local desechable: estas pruebas crean datos ficticios.'
        }
    }
    $env:SUPABASE_TEST_DATABASE_URL = $localStatus.DB_URL -replace '^postgresql://', 'postgresql+psycopg://'
    $env:SUPABASE_TEST_URL = $localStatus.API_URL
    $env:SUPABASE_TEST_PUBLISHABLE_KEY = $localStatus.PUBLISHABLE_KEY
    if (-not $env:SUPABASE_TEST_PUBLISHABLE_KEY) { $env:SUPABASE_TEST_PUBLISHABLE_KEY = $localStatus.ANON_KEY }
    $env:SUPABASE_TEST_SECRET_KEY = $localStatus.SECRET_KEY
    if (-not $env:SUPABASE_TEST_SECRET_KEY) { $env:SUPABASE_TEST_SECRET_KEY = $localStatus.SERVICE_ROLE_KEY }
    New-Item -ItemType Directory -Path (Join-Path $repositoryRoot 'output') -Force | Out-Null
    $env:PHASE7_ML_REPORT = Join-Path $repositoryRoot 'output/phase7-ml-performance.json'
    $env:LOCAL_WORKFLOW_CAPTURE_DIR = Join-Path $repositoryRoot 'output/phase7-local-workflow'

    Invoke-LocalCheck 'restricciones y permisos SQL' { npx.cmd --yes supabase test db }
    if ($IntegrationOnly) {
        Push-Location backend
        try {
            Invoke-LocalCheck 'integración PostgreSQL y ML' { & ./.venv/Scripts/python.exe -m pytest tests/integration }
            Invoke-LocalCheck 'Ruff' { & ./.venv/Scripts/python.exe -m ruff check . }
        }
        finally { Pop-Location }
    }
    else {
        Invoke-LocalCheck 'frontend, backend e integración PostgreSQL' { & ./scripts/verify.ps1 }
    }
    Push-Location frontend
    try {
        if (-not $IntegrationOnly) {
            Invoke-LocalCheck 'E2E con API controlada' { npm.cmd run test:e2e -- admin-quotes.spec.ts quote-flow.spec.ts payment-voucher.spec.ts order-history.spec.ts }
        }
        Invoke-LocalCheck 'taller con Auth, FastAPI y PostgreSQL reales' {
            npm.cmd run test:e2e -- --config playwright.integration.config.ts
        }
    }
    finally { Pop-Location }
    if ($IntegrationOnly) { Write-Host 'Integración local aprobada.' }
    else { Write-Host 'Bloque local aprobado.' }
    Write-Host 'Tiempos ML y capturas del recorrido guardados en output/.'
}
finally {
    Pop-Location
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
}
