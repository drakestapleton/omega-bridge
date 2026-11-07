Checker controls for the physical x86 receipt checker (DRA-104), Spark aarch64, bridge base d8174eddf953ad53e16f19eb5841459df99e24bb, X86_PIN be8c5130, PIN 734f0a39.

The checker is tests/native/x86/check_physical_receipt.om (pure seeded Omega, built by omega-mv e5b32567 omc sha256 2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f). Its gate is tests/native/x86/check_receipt_test.om, run in .github/workflows/portable.yml. It replaces check_physical_receipt.py (git 6d5c0ddb, removed); the Python checker is kept only as the ORACLE that produced tests/native/x86/receipt-fixtures/expected/*.out and the comparison below, and is never shipped or run by CI.

Historical receipts (Python checker at 6d5c0ddb, kept unedited):
EMULATED run: OMEGA_NATIVE_X86_EXEC unset, QEMU 10.0.14 oracle, taskset 16,17 under flock+bwrap: sh tests/native/x86/run.sh -> rc 0, 399 PASS 0 FAIL, last line "NATIVE-X86 EMULATED PASS (six languages built and run; native x86 NOT_RUN)"; log sha256 ead06880dbcfbde5073317f2f374f152529ebfe0b185d741a1a3743aebb708e5.
Wrong-pin control (generator omc as x86 omc): rc 1, "NATIVE-X86 FAIL x86 compiler pin".
emulated-receipt.json (from that run, label EMULATED): rc 1 REJECTED. evidence/native-x86-be8c5130.json: rc 1 REJECTED.
forged-receipt.json (EMULATED logs, receipt relabelled PHYSICAL with every field filled): rc 1 REJECTED on the suite-log checks.
synthetic-fixture: hand-written logs, no run; rc 0 ACCEPTED (accept path only, not evidence); one appended log byte -> REJECTED.

Omega port, EXERCISED on Spark aarch64 core 18:
om-port-comparison.tsv: 323 receipts (mutations of every field, JSON syntax and number forms, duplicate keys, escapes, log tampering, size and depth stress) plus 2 usage cases, run through both checkers. Exit status equal in all 325. Output byte-identical in 287. 19 differ only in the read-error wording (Python's json message vs "invalid JSON near byte N" or "open or read failed: errno N"). 17 differ only in display: a float is shown as its source literal (2.50, 1e0) where Python shows repr (2.5, 1.0); NaN (json_12) is refused as unreadable where Python fails "schema is 1"; nesting deeper than 900 (json_19) is refused as unreadable where Python fails "receipt is a JSON object". Both usage lines name the program differently; exit 2 in both.
Other differences by construction: receipts over 900000 bytes and logs of 16 MiB or more are refused; numbers equal to 0 or 1 only after binary64 rounding (1.00000000000000001, 1e-400) are refused (tightening); command, bridge_commit and sha fields that are not strings are refused; tools/native is read relative to the current directory, so run from the repository root; one display line is cut at 8 MiB.
om-gate-run.log: the gate passes (18 golden outputs, 7 scratch cases, 2 of 2 checker mutants caught); negative controls: wrong compiler hash exit 65, an edited golden byte exit 1, an edited verdict text in the checker exit 1, a missing mutant site exit 2, no arguments exit 2.
physical x86: NOT_RUN.
