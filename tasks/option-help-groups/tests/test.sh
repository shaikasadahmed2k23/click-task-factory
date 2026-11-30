#!/bin/bash
# Harbor verifier: copy feature tests in, run the FULL suite, grade.
# Always writes /logs/verifier/reward.txt (0.0 on any harness problem).
mkdir -p /logs/verifier
rm -f /logs/verifier/reward.txt /logs/verifier/outcomes.json

cd /app || exit 1
cp /tests/test_feature_*.py /app/tests/

PYTHONPATH=/tests OUTCOMES_PATH=/logs/verifier/outcomes.json \
  python -m pytest -p outcomes_plugin --continue-on-collection-errors \
  -p no:cacheprovider tests/ > /logs/verifier/pytest.log 2>&1

python /tests/grade.py \
  --outcomes /logs/verifier/outcomes.json \
  --f2p /tests/fail_to_pass.json \
  --p2p /tests/pass_to_pass.json \
  --out /logs/verifier/reward.txt
exit $?
