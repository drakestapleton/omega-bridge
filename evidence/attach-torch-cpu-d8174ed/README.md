# DRA-103 recheck of the framework attachments on main `d8174ed` (2026-11-06)

Host-local CPU runs on the DGX Spark (AArch64), `CUDA_VISIBLE_DEVICES=` empty, cores 16-17, inside
`bwrap --dev-bind / / --dev /dev --proc /proc`. No run in this directory opened the GB10.

Compilers (sha256): `734f0a39319fbfa930bcc62cb30dbf06d47d78e126372b74f5baf478e6126b61` (tools/native `PIN`,
AArch64 OM-1), `2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f` (omega_torch kernels),
`be8c51301307555254fc59e351d281aae1aa096d91521777e33a41c8b446448a` (tools/native `X86_PIN`),
`b1d9cff6d765d85159e14d8346ed946704e32e9ca39554fb22a7c3f23fe0cca3` (omega-mv main `fd3751b3` `seed/out/omc`, git blob `bec7cf3e`).
Toolchains: go1.27.3 linux/arm64, zig 0.17.0, torch 2.14.0+cu130, CPython 3.12.3.

| Check | Command | rc | Last line | Log |
|---|---|---|---|---|
| #23 PyTorch backend | `OMEGA_OMC=<2c82…> python -m unittest -v pytorch/tests/test_omega_torch.py` | 0 | `OK` (22 tests, 3 kernel mutants caught) | `../omega-torch-m1/tests-main-d8174ed.log` |
| #23 negative control | same with `OMEGA_OMC=<734f…>` | 1 | `FAILED (errors=3)`, `omc sha256 … is not the pinned …` | `../omega-torch-m1/tests-main-d8174ed-wrong-omc.log` |
| native call ABI (C, C++, Python, Rust, Zig, Go callers) | `OMEGA_NATIVE_OMC=<734f…> sh tests/native/run.sh` | 0 | `NATIVE-CALL PASS (not run: none)` (35 PASS; zig and go callers 13 lines each; zig and go type mutants caught) | `native.log` |
| native kinds | `OMEGA_NATIVE_OMC=<734f…> sh tests/native/kinds.sh` | 0 | `NATIVE-KINDS PASS` | `kinds.log` |
| bridge suites | `tools/bootstrap.sh` then `tools/test.sh` | 0 | `ALL SUITES RC=0` | `bootstrap.log`, `test-sh.log` |
| #30 `attach/torch` CPU side | `python -m py_compile attach/torch/cudapp_torch.py attach/torch/test_cudapp_torch.py` | 0 | (no output) | `attach-cpu.log` |
| #30 negative control | `sh attach/torch/build.sh <archive without omega_gpu_gemm_ex>` | 1 | `FAIL … has no omega_gpu_gemm_ex` | `attach-cpu.log` |
| #30 GPU row (`attach/torch/test_cudapp_torch.py`) | not run here: it opens the GB10 | — | NOT_RUN in this recheck; the committed chip receipt is `../attach-gb10-20261027T0726Z/` (verdict PASS, mutant caught, EXERCISED on one GB10) | — |
| #20 named length | `../issue-20-const-length/recheck-main-d8174ed.log` | — | see that log | — |

#20 on main: `const N ulong 4` as an array length is accepted, with code byte-identical to the literal
form, by `2c824805` and by omega-mv main `b1d9cff6`, and through `tools/native --target x86linux`
(bindings differ from the literal unit only in the signature comment). The AArch64 OM-1 pin `734f0a39`
still refuses it (`omc: line 8: error 9`, rc 9), directly and through `tools/native` (default target).
An undeclared name is refused with error 16 by every compiler. So #20 stays blocked on moving `PIN` past
omega-mv#806 for AArch64 OM-1 units.
