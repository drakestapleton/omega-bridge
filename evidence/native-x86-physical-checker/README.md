Checker controls for tests/native/x86/check_physical_receipt.py (DRA-104), Spark aarch64, bridge base d8174eddf953ad53e16f19eb5841459df99e24bb, X86_PIN be8c5130, PIN 734f0a39.
EMULATED run: OMEGA_NATIVE_X86_EXEC unset, QEMU 10.0.14 oracle, taskset 16,17 under flock+bwrap: sh tests/native/x86/run.sh -> rc 0, 399 PASS 0 FAIL, last line "NATIVE-X86 EMULATED PASS (six languages built and run; native x86 NOT_RUN)"; log sha256 ead06880dbcfbde5073317f2f374f152529ebfe0b185d741a1a3743aebb708e5.
Wrong-pin control (generator omc as x86 omc): rc 1, "NATIVE-X86 FAIL x86 compiler pin".
emulated-receipt.json (from that run, label EMULATED): rc 1 REJECTED. evidence/native-x86-be8c5130.json: rc 1 REJECTED.
forged-receipt.json (EMULATED logs, receipt relabelled PHYSICAL with every field filled): rc 1 REJECTED on the suite-log checks.
synthetic-fixture: hand-written logs, no run; rc 0 ACCEPTED (accept path only, not evidence); one appended log byte -> REJECTED.
physical x86: NOT_RUN.
