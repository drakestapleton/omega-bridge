#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Invoke with quiet-build tools/test.sh on a shared build host.
python3 tests/native/x86/test_mode_labels.py
tools/build.sh
python3 tests/differential.py
python3 tests/refusals.py
python3 tests/attachments.py
python3 tests/controls.py
python3 tests/robustness.py
sh tests/claimcheck.sh
printf 'ALL SUITES RC=0\n'
