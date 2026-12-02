# Atualiza (git pull) os 3 repositórios, testa tudo em Docker e sobe a stack para um teste de fumaça.
# Uso:  .\scripts\testar.ps1            (tudo)
#       .\scripts\testar.ps1 -SemPull   (não atualiza)
#       .\scripts\testar.ps1 -SemSobe   (não sobe a stack no final)
param([switch]$SemPull, [switch]$SemSobe, [switch]$ComJava)
$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot -Parent)
$falhas = [ordered]@{}

function Passo($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }

if (-not $SemPull) {
    Passo 'git pull'
    foreach ($r in 'calculadora-rtc-gerador-danfse', 'calculadora-rtc-regime-regular', 'calculadora-rtc-simples-nacional') {
        Write-Host "-- $r"
        cmd /c "git -C $r pull --ff-only 2>&1"
        if ($LASTEXITCODE -ne 0) { $falhas["git pull $r"] = "git pull falhou (alterações locais ou histórico divergente em $r)" }
    }
}

$projetos = [ordered]@{
    'app'              = 'app/ e tests/  (ruff + pytest)'
    'gerador-danfse'   = 'calculadora-rtc-gerador-danfse/  (go vet + go test)'
}
if ($ComJava) {
    $projetos['regime-regular']   = 'calculadora-rtc-regime-regular/  (mvn test)'
    $projetos['simples-nacional'] = 'calculadora-rtc-simples-nacional/  (mvn test)'
}
foreach ($p in $projetos.Keys) {
    Passo "teste: $($projetos[$p])"
    $log = Join-Path $env:TEMP "testar-$p.log"
    cmd /c "docker compose --project-directory . -f docker/docker-compose.teste.yml run --rm -T $p 2>&1" | Tee-Object -FilePath $log | Out-Host
    if ($LASTEXITCODE -ne 0) { $falhas["teste $p"] = $log }
}

if (-not $SemSobe) {
    Passo 'build + subida da stack'
    cmd /c 'docker compose up -d --build --wait 2>&1' | Out-Host
    if ($LASTEXITCODE -ne 0) {
        $falhas['stack'] = 'docker compose up falhou: veja "docker compose logs --tail 50"'
        docker compose ps
        docker compose logs --tail 30
    } else {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:9000/saude' -TimeoutSec 10
            Write-Host "app /saude -> $($r.StatusCode)" -ForegroundColor Green
        } catch { $falhas['stack /saude'] = $_.Exception.Message }
    }
}

Passo 'resultado'
if ($falhas.Count -eq 0) { Write-Host 'TUDO OK' -ForegroundColor Green; exit 0 }
Write-Host "$($falhas.Count) FALHA(S):" -ForegroundColor Red
foreach ($k in $falhas.Keys) {
    Write-Host "`n* $k" -ForegroundColor Red
    $v = $falhas[$k]
    if (Test-Path $v) {
        # mostra as linhas que apontam o erro (arquivo:linha, FAILED, ERROR, ruff)
        Select-String -Path $v -Pattern 'FAILED|\[ERROR\]|\.py:\d+:\d+|\.go:\d+|--- FAIL|BUILD FAILURE' |
            Select-Object -First 25 | ForEach-Object { '    ' + $_.Line.Trim() }
        Write-Host "    (log completo: $v)"
    } else { Write-Host "    $v" }
}
exit 1
