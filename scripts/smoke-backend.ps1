$ErrorActionPreference = "Stop"

$backend = Join-Path $PSScriptRoot "..\apps\backend\dist\JARVISBackend.exe"
$backend = [System.IO.Path]::GetFullPath($backend)
if (-not (Test-Path -LiteralPath $backend -PathType Leaf)) {
    throw "Packaged backend executable was not found: $backend"
}

$smokeRoot = Join-Path $env:RUNNER_TEMP ("jarvis-backend-smoke-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $smokeRoot | Out-Null
$stdout = Join-Path $smokeRoot "stdout.log"
$stderr = Join-Path $smokeRoot "stderr.log"
$process = $null

try {
    $env:JARVIS_DATA_DIR = Join-Path $smokeRoot "data"
    $env:JARVIS_ENV = "development"
    $process = Start-Process -FilePath $backend -WorkingDirectory (Split-Path $backend) -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr

    $deadline = (Get-Date).AddSeconds(45)
    $health = $null
    while ((Get-Date) -lt $deadline) {
        if ($process.HasExited) {
            throw "Packaged backend exited with code $($process.ExitCode)."
        }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/v1/health" -TimeoutSec 2
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }

    if ($null -eq $health) {
        throw "Packaged backend did not become healthy within 45 seconds."
    }
    if ($health.status -notin @("READY", "DEGRADED")) {
        throw "Unexpected packaged backend health state: $($health.status)"
    }

    $services = Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/v1/services" -TimeoutSec 5
    $required = @("database", "security_permissions", "documents", "productivity")
    $available = @($services.services | ForEach-Object { $_.service_id })
    foreach ($service in $required) {
        if ($service -notin $available) {
            throw "Packaged backend service registry is missing '$service'."
        }
    }

    Write-Host "Packaged backend smoke test passed. Health=$($health.status); services=$($services.services.Count)."
} catch {
    if (Test-Path -LiteralPath $stdout) { Get-Content -LiteralPath $stdout -Tail 80 }
    if (Test-Path -LiteralPath $stderr) { Get-Content -LiteralPath $stderr -Tail 80 }
    throw
} finally {
    if ($null -ne $process -and -not $process.HasExited) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        $process.WaitForExit()
    }
    Remove-Item Env:JARVIS_DATA_DIR -ErrorAction SilentlyContinue
    Remove-Item Env:JARVIS_ENV -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $smokeRoot -Recurse -Force -ErrorAction SilentlyContinue
}
