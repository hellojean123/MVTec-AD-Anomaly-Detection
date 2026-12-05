#!/usr/bin/env bash
set -euo pipefail
cd /ptpool/home/houjianan/mvtec_ad_anomaly_detection
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-4}"
export OMP_NUM_THREADS=4
export HF_ENDPOINT=https://hf-mirror.com
PY=/ptpool/home/houjianan/miniconda3/envs/mvtec-ad/bin/python
"$PY" -m pytest -q > logs/tests.log 2>&1
"$PY" scripts/download_data.py > logs/prepare.log 2>&1
"$PY" -m src.runner --smoke > logs/smoke.log 2>&1
"$PY" -m src.runner --baseline > logs/baseline.log 2>&1
"$PY" -m src.runner > logs/ablation.log 2>&1
"$PY" scripts/plot_results.py > logs/plots.log 2>&1
"$PY" scripts/audit_results.py > logs/audit.log 2>&1
"$PY" -m pip freeze > results/environment.txt
"$PY" scripts/build_report.py > logs/report.log 2>&1
