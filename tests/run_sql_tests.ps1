# ============================================================================
# FutureMart OLTP Database Test Runner (PowerShell)
# Usage: .\tests\run_sql_tests.ps1 [-Engine podman|docker]
# ============================================================================
param(
    [string]$Engine = "auto"
)

$ContainerName = "futuremart-postgres"
$DbUser = "futuremart_admin"
$DbName = "futuremart_db"

# Auto-detect container engine
if ($Engine -eq "auto") {
    if (Get-Command podman -ErrorAction SilentlyContinue) {
        $Engine = "podman"
    } elseif (Test-Path "$env:LOCALAPPDATA\Programs\Podman\podman.exe") {
        $Engine = "$env:LOCALAPPDATA\Programs\Podman\podman.exe"
    } elseif (Get-Command docker -ErrorAction SilentlyContinue) {
        $Engine = "docker"
    } else {
        Write-Error "Neither Docker nor Podman could be located."
        exit 1
    }
}

Write-Host "Using container runtime: $Engine" -ForegroundColor Cyan
Write-Host "Target container: $ContainerName | DB: $DbName | User: $DbUser`n" -ForegroundColor Cyan

$TestFile = "tests/FutureMart OLTP Validation Tests.sql"

if (Test-Path $TestFile) {
    Write-Host ">>> Executing $TestFile ..." -ForegroundColor Yellow
    Get-Content $TestFile | & $Engine exec -i $ContainerName psql -U $DbUser -d $DbName
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Test $TestFile failed with exit code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
} else {
    Write-Error "Validation test file $TestFile not found."
    exit 1
}

Write-Host "`nAll SQL Database Tests Passed Successfully!" -ForegroundColor Green
