#!/usr/bin/env bash
# Cài BOLT HYBRID V1 (bản time-guard) vào /opt/bolt trên Ubuntu 24.04 (hoặc WSL). Chạy bằng quyền root:
#   bash scripts/setup_bolt.sh <đường dẫn tới bản clone ITHackPackingSolver>
set -euo pipefail
source_repo=$(realpath "$1")
home=/opt/bolt

grep -qw avx2 /proc/cpuinfo || { echo "CPU không có AVX2, BOLT không chạy được." >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -qy python3-venv
python3 -c 'import sys; assert sys.version_info[:2] == (3, 12), "BOLT cần Python 3.12"'

rm -f "$home"/ready*
rm -rf "$home/repo" "$home/venv"
mkdir -p "$home/repo/experiments"
# Chép vào ổ Linux: đọc từ ổ Windows chậm hơn nhiều và không giữ quyền chạy.
cp -r "$source_repo/experiments/hybrid_v1" "$home/repo/experiments/"
rm -rf "$home/repo/experiments/hybrid_v1/.runtime"
python3 -m venv "$home/venv"
"$home/venv/bin/pip" install -q -r "$source_repo/requirements.lock.txt" threadpoolctl==3.6.0
"$home/venv/bin/python" "$home/repo/experiments/hybrid_v1/run.py" --verify-only --variant time-guard
"$home/venv/bin/python" "$home/repo/experiments/hybrid_v1/run.py" --prepare-runtime
chmod -R a+rX "$home"
touch "$home/ready-time-guard"
echo "Đã cài BOLT vào $home."
