#!/usr/bin/env python3
"""Check a physical x86-64 receipt against docs/NATIVE-X86-PHYSICAL.md.

usage: python3 tests/native/x86/check_physical_receipt.py RECEIPT.json [LOGDIR]

LOGDIR defaults to the receipt path without `.json`
(evidence/native-x86-physical-<pin8>/). The checker reads only the receipt, its
four logs and tools/native; it runs no compiler, caller or emulator. It refuses
any receipt that is not a PHYSICAL NATIVE_PASS at the current x86 pin, including
every EMULATED or VIRTUAL receipt, and any receipt whose logs do not show the
suite's own NATIVE PASS line with virtualization=none and the hypervisor flag clear.
Passing this check is a format and consistency check; it is not itself a run.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
LOGS = ("x86-native.log", "x86-native-controls.log",
        "x86-native-wrongpin.log", "x86-native-mut.log")
TOOLCHAINS = ("gcc", "g++", "rustc", "zig", "go", "python")
# (command must contain, exit, result must contain) for the four runbook commands.
COMMANDS = (
    ("OMEGA_NATIVE_X86_EXEC=native sh tests/native/x86/run.sh", 0, "NATIVE-X86 NATIVE PASS"),
    ("OMEGA_NATIVE_X86_EXEC=native python3 tests/native/x86/test_build_failures.py", 0, "NATIVE-X86 CONTROLS PASS"),
    ("OMEGA_NATIVE_X86_OMC=", 1, "FAIL x86 compiler pin"),
    ("tools/native --target x86linux", 1, "refused"),
)

failures = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name, flush=True)
    if not ok:
        failures.append(name)
    return ok


def text(value):
    return isinstance(value, str) and value.strip() != ""


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    path = Path(argv[1])
    logdir = Path(argv[2]) if len(argv) == 3 else path.with_suffix("")
    try:
        receipt = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        check("receipt is readable JSON (" + str(error) + ")", False)
        return finish()
    if not check("receipt is a JSON object", isinstance(receipt, dict)):
        return finish()
    native = (ROOT / "tools/native").read_text()
    pins = {key: re.search(r"^" + key + r"=([0-9a-f]{64})$", native, re.M) for key in ("PIN", "X86_PIN")}
    x86_pin = pins["X86_PIN"].group(1) if pins["X86_PIN"] else None
    base_pin = pins["PIN"].group(1) if pins["PIN"] else None

    check("schema is 1", receipt.get("schema") == 1)
    check("label is PHYSICAL (got " + repr(receipt.get("label")) + ")", receipt.get("label") == "PHYSICAL")
    check("status is NATIVE_PASS (got " + repr(receipt.get("status")) + ")", receipt.get("status") == "NATIVE_PASS")
    check("native_x86 is PASS (got " + repr(receipt.get("native_x86")) + ")", receipt.get("native_x86") == "PASS")
    check("receipt nowhere says EMULATED", "EMULATED" not in json.dumps(receipt))
    check("bridge_commit is a full sha", bool(re.fullmatch(r"[0-9a-f]{40}", str(receipt.get("bridge_commit", "")))))
    check("x86_omc_sha256 is the tools/native X86_PIN", x86_pin is not None and receipt.get("x86_omc_sha256") == x86_pin)
    check("baseline_omc_sha256 is the tools/native PIN", base_pin is not None and receipt.get("baseline_omc_sha256") == base_pin)
    check("file name carries the x86 pin prefix",
          x86_pin is not None and path.name == "native-x86-physical-" + x86_pin[:8] + ".json")

    host = receipt.get("host") if isinstance(receipt.get("host"), dict) else {}
    check("host.virtualization is none (got " + repr(host.get("virtualization")) + ")", host.get("virtualization") == "none")
    check("host.hypervisor_flag is no (got " + repr(host.get("hypervisor_flag")) + ")", host.get("hypervisor_flag") == "no")
    for field in ("cpu_model", "kernel", "os"):
        check("host." + field + " is recorded", text(host.get(field)))
    binfmt = host.get("binfmt_qemu_aarch64") if isinstance(host.get("binfmt_qemu_aarch64"), dict) else {}
    check("host.binfmt_qemu_aarch64 interpreter and version recorded",
          text(binfmt.get("interpreter")) and text(binfmt.get("version")))
    check("host.binfmt_qemu_aarch64 sha256 recorded", bool(re.fullmatch(r"[0-9a-f]{64}", str(binfmt.get("sha256", "")))))
    tools = receipt.get("toolchains") if isinstance(receipt.get("toolchains"), dict) else {}
    for tool in TOOLCHAINS:
        check("toolchains." + tool + " version recorded", text(tools.get(tool)))

    commands = receipt.get("commands") if isinstance(receipt.get("commands"), list) else []
    check("four runbook commands recorded (got " + str(len(commands)) + ")", len(commands) == len(COMMANDS))
    for index, (needle, code, result) in enumerate(COMMANDS):
        entry = commands[index] if index < len(commands) and isinstance(commands[index], dict) else {}
        check("command %d is the runbook command (%s)" % (index + 1, needle), needle in str(entry.get("command", "")))
        check("command %d exit is %d (got %r)" % (index + 1, code, entry.get("exit")), entry.get("exit") == code)
        check("command %d result names %s" % (index + 1, result), result in str(entry.get("result", "")))

    hashes = receipt.get("logs_sha256") if isinstance(receipt.get("logs_sha256"), dict) else {}
    logs = {}
    for name in LOGS:
        log = logdir / name
        if check("log " + name + " present in " + str(logdir), log.is_file()):
            data = log.read_bytes()
            check("log " + name + " sha256 matches receipt", hashes.get(name) == hashlib.sha256(data).hexdigest())
            logs[name] = data.decode(errors="replace")
    positive = logs.get("x86-native.log", "")
    lines = positive.splitlines()
    check("suite log ends with the NATIVE PASS line",
          bool(lines) and lines[-1].startswith("NATIVE-X86 NATIVE PASS ") and "virtualization=none" in lines[-1])
    check("suite log never ran EMULATED", "EMULATED" not in positive)
    check("suite log shows virtualization=none", "INFO virtualization=none" in lines)
    check("suite log shows hypervisor flag clear", "INFO cpu hypervisor flag=no" in lines)
    check("suite log has no FAIL line", not any(line.startswith("FAIL ") for line in lines))
    check("suite log cpu model matches receipt", "INFO cpu model=" + str(host.get("cpu_model")) in lines)
    check("suite log kernel matches receipt", "INFO kernel=" + str(host.get("kernel")) in lines)
    controls = logs.get("x86-native-controls.log", "")
    check("controls log reports NATIVE CONTROLS PASS",
          any(line.startswith("NATIVE-X86 CONTROLS PASS (NATIVE") for line in controls.splitlines()))
    check("wrong-pin log refuses the x86 compiler pin",
          "NATIVE-X86 FAIL x86 compiler pin" in logs.get("x86-native-wrongpin.log", ""))
    check("mutated-compiler log is refused by tools/native",
          "tools/native: x86 omc sha256" in logs.get("x86-native-mut.log", ""))
    return finish()


def finish():
    if failures:
        print("PHYSICAL-RECEIPT REJECTED (%d failed: %s)" % (len(failures), "; ".join(failures[:4])), flush=True)
        return 1
    print("PHYSICAL-RECEIPT ACCEPTED (format and log consistency only; not a run)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
