#!/bin/bash
# Decentralized play recognition study, steps 2-6 (after step 1's deadlines). Resumable.
cd "$(dirname "$0")/.."
until grep -q DPR_DELAY_DONE data/dpr_queue.log && [ -f reports/decentral/preconditions/preconditions.json ]; do sleep 120; done
echo "== step 4 recognizer: $(date +%T)"
[ -f reports/decentral/recognizer/README.md ] || python scripts/dpr_recognizer.py record --train-games 600 --test-games 120 --workers 4 || exit 1
python scripts/dpr_recognizer.py train --epochs 6 --workers 4 --threads 4 || exit 1
[ -f reports/decentral/recognizer/README.md ] || python scripts/dpr_recognizer.py report --workers 4 --threads 4 || exit 1
echo "DPR_RECOGNIZER_DONE $(date +%T)"
echo "== step 2 consensus tables: $(date +%T)"
[ -f reports/decentral/consensus/README.md ] || python scripts/dpr_consensus_tables.py --games 40 --workers 4 || exit 1
echo "DPR_CONSENSUS_DONE $(date +%T)"
echo "== step 3 frontier: $(date +%T)"
python scripts/dpr_frontier.py run --team central --games 40 || exit 1
python scripts/dpr_frontier.py run --team caller-a --games 40 || exit 1
python scripts/dpr_frontier.py run --team caller-b --games 40 || exit 1
python scripts/dpr_frontier.py report || exit 1
echo "DPR_FRONTIER_NOSENSE_DONE $(date +%T)"
echo "== step 5 frontier with sensing: $(date +%T)"
python scripts/dpr_frontier.py run --team sensing --games 30 --k 0,1,2,3,5 --f 0.25,0.5,1.0 || exit 1
python scripts/dpr_frontier.py report || exit 1
echo "DPR_FRONTIER_SENSE_DONE $(date +%T)"
echo "== step 6 comparison (k 3, f 0.5; 70 games): $(date +%T)"
for t in central none caller-a caller-b sensing; do
  python scripts/dpr_frontier.py run --team $t --tag _cmp --games 70 --k 3 --f 0.5 || exit 1
done
python scripts/dpr_frontier.py run --team sensing --tag _cmp_k0 --games 70 --k 0 --f 0.5 || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _cmp_norec --games 70 --k 3 --f 0.5 --extra '{"recognizer": null}' || exit 1
echo "== step 6 design choices: $(date +%T)"
D='--games 70 --k 3 --f 0.5'
python scripts/dpr_frontier.py run --team sensing --tag _dc_switch0 $D --extra '{"consensus_overrides": {"switch_margin": 0.0}}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_switch05 $D --extra '{"consensus_overrides": {"switch_margin": 0.05}}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_nodelay $D --extra '{"delay_aware": false}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_top1 $D --extra '{"list_len": 1}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_conf04 $D --extra '{"consensus_overrides": {"confidence": 0.4}}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_conf08 $D --extra '{"consensus_overrides": {"confidence": 0.8}}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_exact $D --extra '{"recognizer": "models_decentral/recognizer_exact.pt"}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_delta05 $D --extra '{"consensus_overrides": {"delta": 0.05}}' || exit 1
python scripts/dpr_frontier.py run --team sensing --tag _dc_tau20 $D --extra '{"consensus_overrides": {"tau": 0.20}}' || exit 1
python scripts/dpr_frontier.py run --team caller-b --tag _dc_hold1 $D --extra '{"hold_down_s": 1.0}' || exit 1
python scripts/dpr_frontier.py run --team caller-b --tag _dc_ballholder $D --extra '{"designated": "ball_holder"}' || exit 1
python scripts/dpr_frontier.py report || exit 1
echo "DPR_ALL_DONE $(date +%T)"
