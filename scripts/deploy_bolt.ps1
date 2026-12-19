# Đưa web kèm BOLT lên Cloud Run. Chạy từ thư mục gốc của repo:
#   powershell -ExecutionPolicy Bypass -File scripts/deploy_bolt.ps1 -Project MA_DU_AN [-BuildAccount EMAIL] [-Try]
# -Try: chỉ tạo địa chỉ thử https://bolt---..., người xem vẫn ở bản cũ.
param(
    [Parameter(Mandatory)] [string] $Project,
    [string] $Solver = "../ITHackPackingSolver",
    [string] $Region = "asia-east1",
    [string] $BuildAccount,
    [switch] $Try
)
$ErrorActionPreference = "Stop"
$stage = Join-Path ([IO.Path]::GetTempPath()) "xep-rap-bolt-$PID"
New-Item -ItemType Directory $stage, "$stage/bolt", "$stage/Demo_Hackathon" | Out-Null
try {
    Copy-Item -Recurse web, algorithms, examples, solve_layout.py, validate_layout.py $stage
    # Có cả 1.000 test của ban tổ chức (đã công khai tại github.com/miqua2308/ITHackathon) nếu máy này có ZIP đó.
    Copy-Item Demo_Hackathon/*.zip "$stage/Demo_Hackathon"
    Copy-Item Dockerfile.bolt "$stage/Dockerfile"
    Copy-Item -Recurse "$Solver/experiments/hybrid_v1" "$stage/bolt"
    Copy-Item "$Solver/requirements.lock.txt" "$stage/bolt"
    Get-ChildItem $stage -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
    $options = @("--project", $Project, "--region", $Region, "--execution-environment", "gen2", "--quiet")
    if ($BuildAccount) { $options += "--build-service-account", "projects/$Project/serviceAccounts/$BuildAccount" }
    if ($Try) { $options += "--no-traffic", "--tag", "bolt" }
    $ErrorActionPreference = "Continue"  # gcloud ghi tiến độ ra stderr.
    gcloud run deploy xep-rap --source $stage @options
    if ($LASTEXITCODE) { throw "gcloud dừng với mã $LASTEXITCODE" }
} finally {
    Remove-Item -Recurse -Force $stage
}
