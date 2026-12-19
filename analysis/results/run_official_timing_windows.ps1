# 노트북(Windows) 공식 계산시간 측정 실행 스크립트 — v3 추가 측정(2026-12-19).
# 저장소 루트에서 실행: powershell -ExecutionPolicy Bypass -File analysis\results\run_official_timing_windows.ps1
# 하는 일:
#   1) 저장소 안에 .venv를 만들고 lanechange/requirements-py39.txt의 고정 버전을 설치한다(Python 3.9).
#   2) golden 회귀(baseline)로 설치가 맞는지 확인한다.
#   3) baseline → v2 → v3 순서로 버전마다 별도 프로세스에서 측정한다(각 100 에피소드, 측정 전 60초 대기).
#      같은 날 같은 조건에서 v2와 v3를 함께 재야 둘을 비교할 수 있어서 baseline·v2도 다시 잰다.
# 전원 조건(AC + Windows 전원 모드 "최고 성능")은 실행 전에 화면으로 확인하고 --power-mode-confirmed를 준다.
param(
    [string]$BasePython = "$env:USERPROFILE\MPC_LINETRACING\.venv\Scripts\python.exe",
    [int]$Episodes = 100,
    [int]$Cooldown = 60
)
$ErrorActionPreference = "Continue"   # PS 5.1은 native 명령의 stderr를 오류로 바꾸므로 Stop을 쓰지 않고 종료 코드로 판정
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$host_ = $env:COMPUTERNAME
$outBase = "lanechange\results\timing_official_v3"
New-Item -ItemType Directory -Force -Path $outBase | Out-Null
$log = Join-Path $outBase "${stamp}_${host_}_run.log"
function Log($m) { $line = "[$(Get-Date -Format s)] $m"; Write-Host $line; Add-Content -Path $log -Value $line -Encoding UTF8 }

Log "repo=$root commit=$(git rev-parse HEAD)"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Log "venv 생성: $BasePython"
    & $BasePython -m venv .venv
}
$py = Join-Path $root ".venv\Scripts\python.exe"
& $py -m pip install --disable-pip-version-check -q -r lanechange\requirements-py39.txt 2>&1 | ForEach-Object { Log "pip: $_" }
if ($LASTEXITCODE -ne 0) { Log "pip 설치 실패 — 측정 중단"; "FAILED pip" | Set-Content (Join-Path $outBase "${stamp}_${host_}_STATUS.txt"); exit 1 }
& $py -m pip freeze | Set-Content -Path (Join-Path $outBase "${stamp}_${host_}_pip_freeze.txt") -Encoding UTF8
Log "python: $(& $py -c 'import sys;print(sys.version)')"

$env:PYTHONDONTWRITEBYTECODE = "1"
& $py -m lanechange.tests.check_golden 2>&1 | ForEach-Object { Log "golden: $_" }
if ($LASTEXITCODE -ne 0) { Log "golden 실패 — 측정 중단"; "FAILED golden" | Set-Content (Join-Path $outBase "${stamp}_${host_}_STATUS.txt"); exit 1 }

foreach ($v in @("baseline", "v2", "v3")) {
    $out = Join-Path $outBase "${stamp}_${host_}_$v"
    Log "측정 시작: $v → $out"
    & $py analysis\results\official_timing_benchmark_v3.py --version $v --n-episodes $Episodes `
        --power-mode-confirmed --cooldown-before-sec $Cooldown --out-root $out 2>&1 | ForEach-Object { Log "${v}: $_" }
    if ($LASTEXITCODE -ne 0) { Log "측정 실패: $v"; "FAILED $v" | Set-Content (Join-Path $outBase "${stamp}_${host_}_STATUS.txt"); exit 1 }
    Log "측정 끝: $v"
}
"DONE" | Set-Content (Join-Path $outBase "${stamp}_${host_}_STATUS.txt")
Log "전체 완료"
