# Native v2 device/context compiler repin: b8f8f137 -> 6d1b1cf5 (2026-11-10)

Change: the context-format compiler pin (`OMEGA_NATIVE_DEVICE_OMC2`, `src/native.om` `mappin`)
moves from `b8f8f1371bc0303f8da02db8b754e085d5dd852620c8d8d676c5769c233d9195` (omega-mv
`dbedb2ca`, #1047) to `6d1b1cf5a44803389a831b67f750ea4cd1c9f53edfde9d6d9241d7352887f1f8`
(omega-mv `a0d12c250`, `seed/out/omc` from omega-mv main `a59a425b` to `ac7b7724`). The same pin
appears in `tests/native/v2/run.sh`, `AGENTS.md`, `AUDIT_SCOPE.md` and `docs/NATIVE-ABI.md`; all five
were changed. No generator, runtime, test or gate logic changed. Om3BridgeRun showed the bridge on
main refusing the main compiler (rc 110) and passing NATIVE-DEVICE-QUAL on it with a two-line
scratch repin (`evidence/om3-fnmode-run/mainpin-scratch.diff`).

Compiler inputs (sha256 checked by the runner):

| role | path on the Spark | sha256 |
|---|---|---|
| OMEGA_NATIVE_OMC | Om3BridgeRun/pins/omc-734f0a39 | 734f0a39319fbfa930bcc62cb30dbf06d47d78e126372b74f5baf478e6126b61 |
| OMEGA_NATIVE_OMC2 | `git show 7286d61d:seed/out/omc` | 078200466af2dc0452da7793b186d91bc9539f0cf5fafa15bcdb2a48e3bedef7 |
| OMEGA_NATIVE_HOST_OMC2 | L1041/b/2992a68b/seed/out/omc | c000ec029fb85847084a82e345cb7b384cc678a735ed37e9fcbc0f557534b911 |
| OMEGA_NATIVE_DEVICE_OMC2 | omega-mv 0dcf3bd3 worktree seed/out/omc | 6d1b1cf5a44803389a831b67f750ea4cd1c9f53edfde9d6d9241d7352887f1f8 |
| OMEGA_NATIVE_OMC2_SOURCE | same worktree seed/omc/omc.om | (fixpoint source of 6d1b1cf5) |

Toolchains: zig 0.13.0, go 1.27.3 (the versions docs/NATIVE-ABI.md names), cc 13.3.0, Python 3.12.

Run (pool-8 ticket, core 8, nice 19, under bwrap as AUDIT_SCOPE.md says):

    bwrap --dev-bind / / --dev /dev --proc /proc -- sh tests/native/v2/run.sh

- `v2.log`: rc 0, `NATIVE-V2 PASS (not run: none)`, 138 PASS lines, including
  NATIVE-CONTEXT PASS, NATIVE-CONTEXT-RO PASS, NATIVE-CLEANUP PASS, `PASS incompatible
  mapping-compiler format refused`, NATIVE-DEVICE-QUAL PASS (11 mutants; chip NOT_RUN).
- `v2-run1-no-zig-go.log`: the first run without zig/go on PATH: no FAIL line, but
  `NATIVE-V2 NOT_RUN (not run: zig go)`, rc 1. Kept, not a pass.

Negative controls (`negctl.log`):

- `tools/native --host` of `tests/native/v2/om3/fnmap.om` with the old compiler b8f8f137 as
  OMEGA_NATIVE_OMC2: rc 110, nothing installed (`negctl-old-fnmap.log`); with 6d1b1cf5: rc 0.
- `tests/native/v2/run.sh` with the old compiler as OMEGA_NATIVE_DEVICE_OMC2: rc 1,
  `FAIL device OM-2 compiler sha256 b8f8f137..., pinned 6d1b1cf5...` (`negctl-run-old-device.log`).

Limits: AArch64 host only. Device, chip, GPU and x86 are NOT_RUN. The x86 hosted fingerprint
(`xmappin` c5ac9979) is unchanged. omega-mv main's `seed/out/omc` has since moved on to 564c5835
(`cd7c5132`). This repin is the exact requested snapshot 6d1b1cf5; a repin to the newer main
compiler would be a separate reviewed change.
