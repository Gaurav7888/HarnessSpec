#!/bin/bash
#SBATCH -A research
#SBATCH --qos=medium
#SBATCH --partition=u22
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH --time=05:00:00
#SBATCH --job-name=hs-pull30b
#SBATCH --output=logs/%x-%j.out

# CPU only: downloads qwen3-coder:30b (18.6 GB) from registry.ollama.ai (~2.2 MB/s
# from Ada, so ~2.5 h) into this node's /ssd_scratch. No GPU is held during the
# download and nothing large lands in /home2. watch_2080ti.sh submits this job pinned
# to a free 2080 Ti node and swebench_30b.sbatch after it, on the same node.
# A rerun resumes a partial download.

set -euo pipefail
cd ~/code/HarnessSpec
PY=~/venvs/ai-cu121/bin/python
export OLLAMA_MODELS=/ssd_scratch/$USER/ollama-models HARNESSSPEC_MODEL_PIN=pilot/model_30b.json
mkdir -p "$OLLAMA_MODELS"
RUN=~/runs/hs-30b; mkdir -p "$RUN"
echo "job=$SLURM_JOB_ID node=$(hostname) start=$(date -Is) commit=$(git rev-parse --short HEAD)"
df -h /ssd_scratch | tail -1

source scripts/ada/ollama_job.sh
ALLOW_CPU=1 start_ollama "$RUN/pull-ollama-$SLURM_JOB_ID.log"
ensure_model qwen3-coder:30b
"$OLLAMA_BIN" list
# The same digest check every run makes; fails the job (and so the dependent run) on a mismatch.
PYTHONPATH=src $PY -c "from harnessspec.llm import OllamaClient; OllamaClient(host='$OLLAMA_HOST_URL'); print('digest matches pilot/model_30b.json')"
echo "end=$(date -Is)"
