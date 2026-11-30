#!/bin/bash
# Login-node watcher (as in TRM's submit_watch*.sh): waits until a 2080 Ti node is
# fully idle, then submits the CPU-only model download pinned to it and the 35B run
# after it on the same node. Polls every 5 minutes; costs nothing while waiting.
#   cd ~/code/HarnessSpec && setsid nohup bash scripts/ada/watch_2080ti.sh > logs/watch_2080ti.log 2>&1 < /dev/null &
set -euo pipefail
cd ~/code/HarnessSpec
mkdir -p logs ~/runs/hs-35b
while :; do
  NODE=$(sinfo -p u22 -h -N -o "%N %f %t" | awk '/2080ti/ && $3 == "idle" {print $1; exit}')
  [ -n "$NODE" ] && break
  echo "no idle 2080 Ti node $(date -Is)"
  sleep 300
done
PULL=$(sbatch --parsable --nodelist="$NODE" scripts/ada/pull_model.sbatch)
RUNJ=$(sbatch --parsable --nodelist="$NODE" --dependency=afterok:"$PULL" scripts/ada/swebench_35b.sbatch)
echo "node=$NODE pull=$PULL run=$RUNJ submitted=$(date -Is) commit=$(git rev-parse --short HEAD)" | tee -a ~/runs/hs-35b/ledger.txt
