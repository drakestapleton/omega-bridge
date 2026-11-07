# Conformance evidence

Fixtures are deterministic (`gen_fixtures.py`, splitmix64) and are hashed in
`artifacts.sha256`. The independent judge is `oracle.py`; `verify.py` also
mutates an accepted output and the wrong head map and requires both to fail.

Latest host run (2026-10-23, CPU):

```
sh conformance/run.sh
{"checks": 12, "fixture": "gqa-causal-v1", "fail": 0, "max_abs_error": 2.6951e-07}
{"checks": 11, "fixture": "matmul-v1", "fail": 0, "max_abs_error": 0}
DEVICE RUNS: NOT_RUN (pass --device inside an authorized spark-window)
CONFORMANCE HARNESS PASS
```

The 4x5x3 matmul fixture is exact in fp32, so it does not distinguish fp32 from
fp64 accumulation. The CPU block above predates the GPU runs. Every GPU result
must carry a `SPARK_WINDOW` id and is not independently attested beyond that.

GB10 device runs (2026-11-07, DRA-105): `tools/run-device-window.sh` ran
`conformance/run.sh --device` six times per window. In window
`20261107T030848Z-b5d44f` (`evidence/device-window/L939-w3/`) all six printed
`CONFORMANCE HARNESS PASS`: Omega native GPU matmul 12 checks max abs error 0
and GQA 13 checks 2.39e-07; MAX 26.7 GPU matmul 12 checks 0 and GQA 13 checks
2.70e-07. Earlier windows and their failures are listed in
`evidence/device-window/README.md`.
