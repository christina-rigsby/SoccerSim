#!/bin/bash
# Pool v10 (D-065): distinct styles. Retrain the critic and selector, rebuild the adopted experts
# (iteration 0, keep_15 and chance_180), copy them to models_best/, then evaluate against the new styles.
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1
grep -q SELECTOR_DONE data/pipeline_v10.log 2>/dev/null || STOP_AFTER=selector SKIP_TRIAL=1 bash scripts/pipeline.sh >> data/pipeline_v10.log 2>&1 || exit 1
echo "== v10 selector ready $(date +%T)"
if ! grep -q "experts copied" data/v10_queue.log 2>/dev/null; then
python scripts/expert.py --objective keep_15 --games 300 --iterations 1 || exit 1
python scripts/expert.py --objective chance_180 --games 100 --iterations 1 || exit 1
for o in keep_15 chance_180; do
  mkdir -p models_best/expert/$o && cp -r data/models/expert/$o/iter_0 models_best/expert/$o/
done
echo "== experts copied $(date +%T)"
fi
python scripts/objectives.py --teams library selector_latest best@objective --scenarios 100 \
  --objectives shot_60 keep_15 win_back_20 --out reports/objectives/pool_v10_short || exit 1
python scripts/objectives.py --teams library selector_latest best@objective --scenarios 50 \
  --objectives chance_180 --out reports/objectives/pool_v10_long || exit 1
echo V10_DONE
