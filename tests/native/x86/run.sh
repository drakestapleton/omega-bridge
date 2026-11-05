#!/bin/sh
# Cross-build every ABI v2 caller, then execute under qemu-x86_64 (default) or,
# with OMEGA_NATIVE_X86_EXEC=native on an x86-64 host, directly on the host CPU.
# See suite.py for prerequisites and docs/NATIVE-X86-PHYSICAL.md for the runbook.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
exec python3 "$ROOT/tests/native/x86/suite.py" "$@"
