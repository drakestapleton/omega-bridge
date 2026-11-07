Fixtures for tests/native/x86/check_receipt_test.om. None of them is evidence of a run.

- accept/: a synthetic PHYSICAL receipt and four hand-written logs whose hashes it records; the checker must accept it (accept path only).
- forged/: the same receipt shape over the EMULATED suite and controls logs of evidence/native-x86-pr44-merge; it must be rejected on the suite-log checks.
- edge/NAME/: receipts that probe duplicate keys, escapes, value display, number forms and wrong types; each is checked against accept/'s logs.
- expected/NAME.out: the whole stdout of the replaced Python checker (git 6d5c0ddb, ORACLE, not shipped) for each case; the Omega checker must reproduce it byte for byte, and its last line sets the expected exit status.
