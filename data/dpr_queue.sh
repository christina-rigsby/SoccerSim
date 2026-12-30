#!/bin/bash
# Decentralized play recognition study: long-running steps, resumable (rerun after a restart).
cd "$(dirname "$0")/.."
echo "== delay collect: start $(date +%T)"
python scripts/dpr_delay_tolerance.py collect --moments 20 --task-moments 12 --role-replays 16 --task-replays 8 || exit 1
python scripts/dpr_delay_tolerance.py report --moments 20 --task-replays 8 || exit 1
echo "DPR_DELAY_DONE $(date +%T)"
