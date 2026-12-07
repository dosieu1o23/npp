# 서버의 v5 생산 결과(raw_v5, logs)를 로컬 data/aop_v5/로 가져온다.
# 계획 파일은 plan/에 이미 있으므로 가져오지 않는다.
#
# 사용 (저장소 맨 위에서):
#   powershell -ExecutionPolicy Bypass -File add/scripts/fetch_v5.ps1
#   powershell -ExecutionPolicy Bypass -File add/scripts/fetch_v5.ps1 -ServerDir "~/.../aop_v5"   # 서버 폴더가 다르면
#
# - 서버 폴더 = run_batch_v5.py가 있는 scripts/의 상위 폴더(그 안에 raw_v5/, logs/가 있다).
# - 서버에서는 읽기만 한다(scp 복사). 서버 파일은 지우거나 바꾸지 않는다.
# - 로컬의 같은 이름 파일은 서버 것으로 덮어쓴다(raw 로그는 추가만 되고, logs/batch_v5_runs.csv는 최신으로 바뀜).
# - 비밀번호는 scp가 직접 묻는다.
param(
    [string]$Server = "runtime@10.74.16.135",
    [string]$ServerDir = "~/FastCNS_RL/cc/ihs/dev/server2/simulator/test/aop_data/aop_v5"
)
$ErrorActionPreference = "Stop"
$Repo = Split-Path (Split-Path $PSScriptRoot)   # add/scripts → 저장소 맨 위
$Dest = Join-Path $Repo "data\aop_v5"
New-Item -ItemType Directory -Force $Dest | Out-Null

# 1) 임시 폴더로 받는다 (중간에 끊겨도 data/aop_v5가 반쯤 섞이지 않게)
$Tmp = Join-Path $env:TEMP ("fetch_v5_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
New-Item -ItemType Directory -Force $Tmp | Out-Null
Write-Host "서버 $Server`:$ServerDir 에서 raw_v5, logs 받는 중 → $Tmp"
scp -r "${Server}:${ServerDir}/raw_v5" "${Server}:${ServerDir}/logs" "$Tmp"
if ($LASTEXITCODE -ne 0) { throw "scp 실패 (서버 경로·접속 확인). 로컬 data/aop_v5는 바뀌지 않았다." }

# 2) 받은 것을 data/aop_v5에 합친다 (기존 파일 유지, 같은 이름만 덮어씀)
$before = @(Get-ChildItem (Join-Path $Dest "raw_v5") -Recurse -File -ErrorAction SilentlyContinue).Count
foreach ($d in "raw_v5", "logs") {
    $src = Join-Path $Tmp $d
    if (Test-Path $src) { Copy-Item $src $Dest -Recurse -Force }
}
$after = @(Get-ChildItem (Join-Path $Dest "raw_v5") -Recurse -File).Count
Remove-Item $Tmp -Recurse -Force

# 3) 요약: raw 파일 수, 실행 기록에서 v5b(_r05)·v5c(_r06) 상태
Write-Host "raw_v5 파일: $before → $after"
$runs = Join-Path $Dest "logs\batch_v5_runs.csv"
if (Test-Path $runs) {
    $rows = Import-Csv $runs
    foreach ($tag in "_r05", "_r06") {
        $sel = $rows | Where-Object { $_.name -like "*$tag*" }
        $ok = @($sel | Where-Object { $_.status -eq "ok" }).Count
        Write-Host ("{0}: 기록 {1}개, ok {2}개" -f $tag, @($sel).Count, $ok)
    }
}
Write-Host "다음: python add/scripts/make_metadata_v5b.py"
