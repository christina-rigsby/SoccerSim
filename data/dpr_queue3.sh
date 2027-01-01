#!/bin/bash
# Study follow-ups: the untested design choices (styles as in step 6), step 6 against the distinct
# styles (pool v10), step 7 extensions (information quality, recognizer extensions).
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1
W=${W:-2}
F="python scripts/dpr_frontier.py run --games 70 --k 3 --f 0.5 --workers $W"
echo "== design choices (v9 styles) $(date +%T)"
DPR_STYLES=v9 $F --team caller-b --tag _dc_acks --extra '{"acks": true}' || exit 1
DPR_STYLES=v9 $F --team caller-b --tag _dc_kpos --extra '{"k_alloc": "position"}' || exit 1
DPR_STYLES=v9 $F --team caller-b --tag _dc_kurg --extra '{"k_alloc": "urgency"}' || exit 1
DPR_STYLES=v9 $F --team sensing --tag _dc_kpos --extra '{"k_alloc": "position"}' || exit 1
DPR_STYLES=v9 $F --team sensing --tag _dc_kurg --extra '{"k_alloc": "urgency"}' || exit 1
DPR_STYLES=v9 $F --team sensing --tag _dc_commit03 --extra '{"consensus_overrides": {"commit_weight": 0.3}}' || exit 1
DPR_STYLES=v9 $F --team sensing --tag _dc_commit06 --extra '{"consensus_overrides": {"commit_weight": 0.6}}' || exit 1
python scripts/dpr_compare.py > /dev/null
echo "== step 6 v10 styles $(date +%T)"
for t in central none caller-a caller-b sensing; do $F --team $t --tag _cmp_v10 || exit 1; done
python scripts/dpr_frontier.py run --games 70 --k 0 --f 0.5 --workers $W --team sensing --tag _cmp_k0_v10 || exit 1
python scripts/dpr_compare.py > /dev/null
echo "== information quality $(date +%T)"
for t in caller-b sensing; do
  for s in 10 20 50 120; do $F --team $t --tag _iq_sight$s --extra "{\"perception_overrides\": {\"sight_m\": $s}}" || exit 1; done
  $F --team $t --tag _iq_noise0 --extra '{"perception_overrides": {"pos_noise_per_m": 0.0, "vel_noise_per_m": 0.0, "ball_noise_per_m": 0.0}}' || exit 1
  $F --team $t --tag _iq_noise2 --extra '{"perception_overrides": {"pos_noise_per_m": 0.06, "vel_noise_per_m": 0.08, "ball_noise_per_m": 0.02}}' || exit 1
done
python scripts/dpr_compare.py > /dev/null
echo "== recognizer extensions $(date +%T)"
for v in heldout opponent unseen; do python scripts/dpr_recognizer_ext.py train --variant $v --workers $W --threads $W || exit 1; done
python scripts/dpr_recognizer_ext.py report --workers $W --threads $W || exit 1
python scripts/dpr_compare.py || exit 1
echo "DPR3_DONE $(date +%T)"
