#!/bin/bash
#SBATCH -A research
#SBATCH --qos=medium
#SBATCH --partition=u22
#SBATCH --constraint=2080ti
#SBATCH --gres=gpu:4
#SBATCH -c 40
#SBATCH --mem=110G
#SBATCH --time=12:00:00
#SBATCH --signal=B:USR1@300
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH --exclude=gnode075
#SBATCH --job-name=hs-swebench35b
#SBATCH --output=logs/%x-%j.out

# Supplementary model-scale run: the v2 configuration (A and D, seed 1, repository
# summary) on all ten instances with qwen3.6:35b-a3b (pilot/model_35b.json) in place
# of the pinned 7B. The main results and pilot/model.json are untouched.
#
# One Ollama server spans the four 2080 Tis (22.6 GB of weights, 16k context).
# gnode075 is excluded: its driver is 570 (CUDA 12.8), and cuBLAS failed there
# (job 107196, "an internal operation failed"); the 7B ran on driver 580 nodes.
# If the model is not on this node's /ssd_scratch yet, the job downloads it first
# (22.6 GB, ~3 h, GPUs idle meanwhile; hence the 12 h limit). Freed 2080 Ti nodes
# are taken within minutes, so queueing this job directly holds a place in line,
# where watch_2080ti.sh (a CPU-only download, then this job, on one fully idle node)
# can wait for a moment that never comes. A requeue lands on the same node only by
# chance; on another node it downloads again.
#
# The job opens with the smoke test (digest, CUDA, all layers on GPU, fixture A and
# D) and stops within minutes if any check fails. Rows are resumable, so a requeue
# after the time-limit signal skips finished instances.

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$HOME/code/HarnessSpec}"
PY=~/venvs/ai-cu121/bin/python
export PYTHONUNBUFFERED=1 PYTHONPATH=src HARNESSSPEC_MODEL_PIN=pilot/model_35b.json
# Ollama 0.32 serves qwen35moe one request at a time ("does not currently support
# parallel requests"), so a single worker: queued requests would count against each
# attempt's 900 s wall-clock budget, which the 7B never came near.
export OLLAMA_MODELS=/ssd_scratch/$USER/ollama-models OLLAMA_NUM_PARALLEL=1 OLLAMA_SCHED_SPREAD=1
WORKERS=${WORKERS:-1}
ENVS=$HOME/.conda/envs
PYBIN=$HOME/opt/pybin
mkdir -p "$PYBIN"
for v in 3.6 3.7 3.9 3.10 3.11; do ln -sfn "$ENVS/py${v/./}/bin/python$v" "$PYBIN/python$v"; done
export PATH=$PYBIN:$PATH
WORK=/ssd_scratch/$USER/swebench35b${FIXED:+-fixed}
mkdir -p "$WORK"
export PIP_CACHE_DIR=/ssd_scratch/$USER/pip-cache PIP_DISABLE_PIP_VERSION_CHECK=1
RUN=~/runs/hs-35b; OUT=pilot/swebench_35b; MERGE=35b
# FIXED=1: the "fixed harness" arm. A too-long read range is clamped to 200 lines
# instead of refused, the history keeps the task statement once it outgrows the
# 16k context, and the card allows 60 steps, 16,000 generated tokens and 3,600 s.
if [ "${FIXED:-0}" = 1 ]; then
  export HARNESSSPEC_CLAMP_RANGES=1 HARNESSSPEC_HISTORY_CHARS=40000 \
         HARNESSSPEC_MAX_STEPS=60 HARNESSSPEC_MAX_TOKENS=16000 HARNESSSPEC_MAX_SECONDS=3600
  RUN=~/runs/hs-35b-fixed; OUT=pilot/swebench_35b_fixed; MERGE=35b_fixed
fi
mkdir -p "$RUN" "$OUT"

echo "job=$SLURM_JOB_ID restart=${SLURM_RESTART_COUNT:-0} node=$(hostname) start=$(date -Is) commit=$(git rev-parse --short HEAD)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
DRIVER=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | cut -d. -f1)
if [ "$DRIVER" -lt 580 ]; then
  echo "driver $DRIVER < 580 on $(hostname); cuBLAS failed on such a node (job 107196). Resubmit with --exclude=$(hostname)" >&2
  exit 1
fi
source scripts/ada/ollama_job.sh
start_ollama "$RUN/ollama-$SLURM_JOB_ID.log"
ensure_model qwen3.6:35b-a3b
echo "model ready $(date -Is)"

# Smoke: digest, then fixture A and D end to end (also warms the model).
$PY scripts/ada/smoke_ollama.py --host "$OLLAMA_HOST_URL" --out "$RUN/smoke-$SLURM_JOB_ID"
"$OLLAMA_BIN" ps | tee "$RUN/ps-$SLURM_JOB_ID.txt"
# Partial CPU offload would make every call several times slower.
if ! grep -q "100% GPU" "$RUN/ps-$SLURM_JOB_ID.txt"; then
  echo "model is not fully on the GPUs; stopping" >&2
  exit 1
fi

N=$($PY -c "import json; print(len(json.load(open('pilot/swebench_instances.json'))['instances']))")
worker() {
  local k=$1 i id
  for ((i = k; i < N; i += WORKERS)); do
    id=$($PY -c "import json,sys; print(json.load(open('pilot/swebench_instances.json'))['instances'][int(sys.argv[1])]['instance_id'])" "$i")
    echo "worker=$k instance=$id start=$(date -Is)"
    $PY pilot/run_swebench.py --designers A D --seeds 1 --instances "$id" --repo-summary \
        --workdir "$WORK" --output "$OUT/$id.json" --ollama-host "$OLLAMA_HOST_URL" \
        > "$RUN/w$k-$id.log" 2>&1 || echo "worker=$k instance=$id exit=$?"
    echo "worker=$k instance=$id end=$(date -Is)"
  done
}
PIDS=()
for ((k = 0; k < WORKERS; k++)); do worker "$k" & PIDS+=($!); done
trap 'echo "USR1: requeue"; kill "${PIDS[@]}" 2>/dev/null || true; wait; scontrol requeue $SLURM_JOB_ID' USR1
wait "${PIDS[@]}"
$PY scripts/ada/merge_swebench.py "$MERGE"
echo "end=$(date -Is)"
