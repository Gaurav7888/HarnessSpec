#!/bin/bash
#SBATCH -A research
#SBATCH --qos=medium
#SBATCH --partition=u22
#SBATCH --constraint=2080ti
#SBATCH --gres=gpu:4
#SBATCH -c 40
#SBATCH --mem=110G
#SBATCH --time=08:00:00
#SBATCH --signal=B:USR1@300
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH --job-name=hs-swebench30b
#SBATCH --output=logs/%x-%j.out

# Supplementary model-scale run: the v2 configuration (A and D, seed 1, repository
# summary) on all ten instances with qwen3-coder:30b (pilot/model_30b.json) in place
# of the pinned 7B. The main results and pilot/model.json are untouched.
#
# One Ollama server spans the four 2080 Tis (18.6 GB of weights plus four 16k
# contexts) and serves four workers at once; worker k takes instances k, k+4, k+8.
# The model must already be on this node's /ssd_scratch (pull_model.sbatch), so
# watch_2080ti.sh pins both jobs to one node.
#
# The job opens with the smoke test (digest, CUDA, all layers on GPU, fixture A and
# D) and stops within minutes if any check fails. Rows are resumable, so a requeue
# after the time-limit signal skips finished instances.

set -euo pipefail
cd ~/code/HarnessSpec
PY=~/venvs/ai-cu121/bin/python
export PYTHONUNBUFFERED=1 PYTHONPATH=src HARNESSSPEC_MODEL_PIN=pilot/model_30b.json
export OLLAMA_MODELS=/ssd_scratch/$USER/ollama-models OLLAMA_NUM_PARALLEL=4 OLLAMA_SCHED_SPREAD=1
ENVS=$HOME/.conda/envs
PYBIN=$HOME/opt/pybin
mkdir -p "$PYBIN"
for v in 3.6 3.7 3.9 3.10 3.11; do ln -sfn "$ENVS/py${v/./}/bin/python$v" "$PYBIN/python$v"; done
export PATH=$PYBIN:$PATH
WORK=/ssd_scratch/$USER/swebench30b
mkdir -p "$WORK"
export PIP_CACHE_DIR=/ssd_scratch/$USER/pip-cache PIP_DISABLE_PIP_VERSION_CHECK=1
RUN=~/runs/hs-30b; OUT=pilot/swebench_30b
mkdir -p "$RUN" "$OUT"

echo "job=$SLURM_JOB_ID restart=${SLURM_RESTART_COUNT:-0} node=$(hostname) start=$(date -Is) commit=$(git rev-parse --short HEAD)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
source scripts/ada/ollama_job.sh
start_ollama "$RUN/ollama-$SLURM_JOB_ID.log"
if ! "$OLLAMA_BIN" list | awk '{print $1}' | grep -qx qwen3-coder:30b; then
  echo "qwen3-coder:30b is not on this node's /ssd_scratch; run pull_model.sbatch here first" >&2
  exit 1
fi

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
  for ((i = k; i < N; i += 4)); do
    id=$($PY -c "import json,sys; print(json.load(open('pilot/swebench_instances.json'))['instances'][int(sys.argv[1])]['instance_id'])" "$i")
    echo "worker=$k instance=$id start=$(date -Is)"
    $PY pilot/run_swebench.py --designers A D --seeds 1 --instances "$id" --repo-summary \
        --workdir "$WORK" --output "$OUT/$id.json" --ollama-host "$OLLAMA_HOST_URL" \
        > "$RUN/w$k-$id.log" 2>&1 || echo "worker=$k instance=$id exit=$?"
    echo "worker=$k instance=$id end=$(date -Is)"
  done
}
PIDS=()
for k in 0 1 2 3; do worker "$k" & PIDS+=($!); done
trap 'echo "USR1: requeue"; kill "${PIDS[@]}" 2>/dev/null || true; wait; scontrol requeue $SLURM_JOB_ID' USR1
wait "${PIDS[@]}"
$PY scripts/ada/merge_swebench.py 30b
echo "end=$(date -Is)"
