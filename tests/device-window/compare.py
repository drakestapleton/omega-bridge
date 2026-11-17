#!/usr/bin/env python3
"""compare.py: tools/run-device-window.sh against its Omega successor, on CPU only.

usage: python3 tests/device-window/compare.py OLD_SH NEW_BIN SCRATCH

SCRATCH must not exist. Two identical fake trees are built under it, one per program
(SCRATCH/sh and SCRATCH/om), with a fake `spark-window` first on PATH that runs each row
on the CPU (`open` prints a window id, `run` runs the row, `close` logs the id), fake
cubin_probe / conformance/run.sh / torch test scripts, and a CUDApp git repository with a
fixed commit. No GPU and no real spark-window is touched: PATH is set explicitly and does
not contain ~/.local/bin.

Every case runs both programs with the same arguments and environment and compares exit
status, stdout and stderr (the tree root is replaced by <T>, the program's own name is
normalised, and dash's "NAME: LINE: cannot open X: No such file" becomes the successor's
"run-device-window: cannot open X"), and in device mode the whole evidence directory: rc.txt, every row log,
window.txt (start_utc, end_utc and script_sha256 are checked for form and for the hash of
the program that ran, then masked), the NN-*.out/ copies, NN-*.out.sha256 and cubins/, and
the fake spark-window's close log. A case listed in RC_ONLY compares exit status and
evidence only, because the shell's message there is a shell error text (named per case).

The fake tree root is a git repository whose tracked README is modified (bridge_dirty 1;
the untracked program and evidence are not counted), and the second conformance row writes
a device result file over 64 KiB.

Signal cases: device-signal-closes kills the whole process group mid-row (both close the
window). device-parent-term and device-parent-kill kill only the driver while a row sleeps
on the fake chip; the fake probe logs row-start and row-exit. On SIGTERM both programs close
the window only after the row exited. On kill -9 the shell script never closes (its lease
runs out) and the successor closes after the row exited; that case checks those two
expected outcomes rather than equality, and never accepts a close before row-exit.

om-refuse-wid-* run the successor only: `spark-window open` prints an id that is not
1..4095 bytes of [A-Za-z0-9._-] (or prints over 64 KiB); the successor must exit 3, say so,
run no row and close nothing. The shell script took any output as the id.

device-kill-in-open kills only the driver (kill -9) while `spark-window open` is still running
(FAKE_OPEN_SLEEP): the shell script never closes that window; the successor's closer gets the
id from the open itself and closes the window once the open has exited, and no row runs.

om-refuse-env-* run the successor only: an environment entry over 65535 bytes, or an
environment too large for the execprog packet, is refused with exit 3 before anything is
printed, opened or created. The shell script has no such limit.

Prints one line per case and "COMPARE PASS cases=N" (exit 0) or "COMPARE FAIL ..." (exit 1).
"""
import hashlib
import os
import re
import shutil
import signal
import subprocess
import sys
import time

FAKE_SW = r"""#!/bin/sh
# fake spark-window for compare.py: CPU only
cmd=$1; shift
case $cmd in
  open)
    echo "open $*" >> "$FAKE_LOG"
    [ "${FAKE_OPEN_FAIL:-0}" = 1 ] && { echo "fake open refused" >&2; exit 4; }
    [ -n "${FAKE_OPEN_SLEEP:-}" ] && sleep "$FAKE_OPEN_SLEEP"
    [ -n "${FAKE_WID_BIG:-}" ] && { head -c 70000 /dev/zero | tr '\0' w; echo; exit 0; }
    printf '%s\n\n' "${FAKE_WID-FAKEWID-$3}"
    ;;
  run) exec "$@" ;;
  close) echo "close $*" >> "$FAKE_LOG"; echo "closed $1" ;;
  *) exit 9 ;;
esac
"""
FAKE_PROBE = r"""#!/bin/sh
echo "probe $*"
echo "probe-stderr" >&2
case $1 in --load-only) exit "${FAKE_LOAD_RC:-0}" ;; esac
if [ -n "${FAKE_SLEEP:-}" ]; then
  echo "row-start" >> "$FAKE_LOG"
  sleep "$FAKE_SLEEP"
  echo "row-exit" >> "$FAKE_LOG"
fi
exit 0
"""
FAKE_RUN = r"""#!/bin/sh
d=$(dirname "$0")/build
mkdir -p "$d"
n=$(cat "$d/.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/.n"
echo "row $n $*" > "$d/omega-gpu-row$n.json"
printf 'bin%s' "$n" > "$d/max-gpu-row$n.bin"
echo hidden > "$d/.omega-hidden"
[ "$n" = 2 ] && head -c 70000 /dev/zero | tr '\0' x > "$d/omega-gpu-row$n.json"
# lengths 55..61 (mod 64): the SHA-256 padding cases where the length field spills into a new block
head -c $((54 + n)) /dev/zero | tr '\0' p > "$d/omega-pad-row$n.json"
echo "conformance row $n"
"""
FAKE_TORCH = "#!/bin/sh\necho \"torch test $*\"\nexit 0\n"
PY_TORCH = "#!/bin/sh\n# fake interpreter: torch importable\nexit 0\n"
PY_NOTORCH = "#!/bin/sh\nexit 1\n"

RC_ONLY = {
    # the shell fails `pairs=$2` under set -u with a shell error; the successor refuses in words
    "pairs-no-value",
    # the shell prints its own set -u error for $HOME; the successor names HOME in its message
    "dry-home-unset",
}


def put(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def build_tree(root, prog, is_sh):
    os.makedirs(root)
    tools = os.path.join(root, "tools")
    os.makedirs(tools)
    dst = os.path.join(tools, "run-device-window.sh" if is_sh else "run-device-window")
    shutil.copyfile(prog, dst)
    os.chmod(dst, 0o755)
    put(os.path.join(root, "bin/spark-window"), FAKE_SW, 0o755)
    put(os.path.join(root, "bin/python-torch"), PY_TORCH, 0o755)
    put(os.path.join(root, "bin/python-notorch"), PY_NOTORCH, 0o755)
    put(os.path.join(root, "conformance/run.sh"), FAKE_RUN, 0o755)
    put(os.path.join(root, "conformance/max_runner.py"), "# fake\n")
    put(os.path.join(root, "attach/torch/test_cudapp_torch.py"), FAKE_TORCH, 0o755)
    put(os.path.join(root, "attach/torch/libcudapp_attach.so"), "fake torch lib\n")
    put(os.path.join(root, "home/workspace/maxinterop/venv/bin/python"), PY_TORCH, 0o755)
    c = os.path.join(root, "cudapp")
    put(os.path.join(c, "build/cubin_probe"), FAKE_PROBE, 0o755)
    for stem in ("matmul-16x16x8", "attention-hd128-gqa8"):
        for ext, body in ((".cubin", stem + " cubin\n"), (".json", '{"k":"%s"}\n' % stem)):
            put(os.path.join(c, "build/window-cubins", stem + ext), body)
    put(os.path.join(c, "build/window-cubins/unrelated.cubin"), "not copied\n")
    put(os.path.join(c, "evidence/MAX-INTEROP/68/matmul-16x16x8.cubin"), "stale\n")
    put(os.path.join(c, "build/libomega_gpu.a"), "!<arch>\n")
    genv = dict(os.environ, GIT_AUTHOR_NAME="c", GIT_AUTHOR_EMAIL="c@c", GIT_COMMITTER_NAME="c",
                GIT_COMMITTER_EMAIL="c@c", GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
                GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
    put(os.path.join(root, "README"), "fixed\n")
    put(os.path.join(c, "README"), "fixed\n")
    for args in (["init", "-q", "-b", "main"], ["add", "README"], ["commit", "-q", "-m", "fixed"]):
        subprocess.run(["git", "-C", c] + args, check=True, env=genv)
    for args in (["init", "-q", "-b", "main"], ["add", "README"], ["commit", "-q", "-m", "fixed"]):
        subprocess.run(["git", "-C", root] + args, check=True, env=genv)
    put(os.path.join(root, "README"), "fixed\nmodified\n")
    return dst


def base_env(root, extra):
    env = {
        "PATH": os.path.join(root, "bin") + ":/usr/bin:/bin",
        "HOME": os.path.join(root, "home"),
        "CUDAPP": os.path.join(root, "cudapp"),
        "FAKE_LOG": os.path.join(root, "fake-spark-window.log"),
        "LC_ALL": "C",
    }
    for k, v in extra.items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = v.replace("@T", root)
    return env


def norm(text, root, is_sh):
    text = text.replace(root, "<T>")
    if is_sh:
        text = text.replace("run-device-window.sh", "run-device-window")
        # a failed `< file` redirect in sha_of: dash names the script and its line; the
        # successor writes "run-device-window: cannot open FILE" (same file, same order)
        text = re.sub(r"(?m)^\S+: \d+: cannot open (.*): No such file$",
                      r"run-device-window: cannot open \1", text)
    return text


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def snapshot(root, ledger, prog):
    """The evidence directory as {relative path: normalised content}."""
    snap = {}
    out = os.path.join(root, "evidence/device-window", ledger)
    if os.path.isdir(out):
        for dirpath, dirnames, filenames in os.walk(out):
            dirnames.sort()
            rel = os.path.relpath(dirpath, out)
            snap["dir:" + rel] = ""
            for fn in sorted(filenames):
                p = os.path.join(dirpath, fn)
                body = open(p, "rb").read().decode("utf-8", "replace")
                if fn == "window.txt":
                    body = mask_window(body, prog)
                mode = oct(os.stat(p).st_mode & 0o777)
                snap[os.path.join(rel, fn)] = mode + "\n" + body.replace(root, "<T>")
    log = os.path.join(root, "fake-spark-window.log")
    snap["fake-log"] = open(log).read().replace(root, "<T>") if os.path.exists(log) else ""
    return snap


def mask_window(body, prog):
    lines = []
    for line in body.split("\n"):
        key, _, val = line.partition(" ")
        if key in ("start_utc", "end_utc"):
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", val):
                lines.append("BAD-TIME " + line)
                continue
            now = time.strftime("%Y-%m-%dT%H", time.gmtime())
            ok = abs(time.mktime(time.strptime(val, "%Y-%m-%dT%H:%M:%SZ")) -
                     time.mktime(time.strptime(now, "%Y-%m-%dT%H"))) < 7300
            lines.append(key + (" <time>" if ok else " BAD-CLOCK " + val))
        elif key == "script_sha256":
            lines.append(key + (" <prog>" if val == sha_file(prog) else " BAD-HASH " + val))
        else:
            lines.append(line)
    return "\n".join(lines)


def run_case(name, args, extra, roots, progs, mode, pre=None):
    results = []
    for is_sh in (True, False):
        root = roots[is_sh]
        prog = progs[is_sh]
        argv = (["/bin/sh", prog] if is_sh else [prog]) + args
        env = base_env(root, extra)
        if pre:
            pre(root)
        if mode == "signal":
            p = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 start_new_session=True)
            log = os.path.join(root, "fake-spark-window.log")
            deadline = time.time() + 20
            while time.time() < deadline:
                rc1 = os.path.join(root, "evidence/device-window", args[1], "rc.txt")
                if os.path.exists(rc1) and "01-cubin-matmul" in open(rc1).read():
                    break
                time.sleep(0.05)
            time.sleep(0.3)
            os.killpg(p.pid, signal.SIGTERM)
            so, se = p.communicate(timeout=30)
            time.sleep(1.0)
            rc = "signalled" if p.returncode in (130, -15) else "rc=%d" % p.returncode
            closed = open(log).read() if os.path.exists(log) else ""
            results.append((rc, "close FAKEWID-" + args[1] in closed, ""))
            continue
        if mode in ("parent-term", "parent-kill"):
            p = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            log = os.path.join(root, "fake-spark-window.log")

            def logtext():
                return open(log).read() if os.path.exists(log) else ""

            deadline = time.time() + 30
            while time.time() < deadline and "row-start" not in logtext():
                time.sleep(0.05)
            os.kill(p.pid, signal.SIGTERM if mode == "parent-term" else signal.SIGKILL)
            p.communicate(timeout=60)
            deadline = time.time() + 30
            while time.time() < deadline and "row-exit" not in logtext():
                time.sleep(0.05)
            time.sleep(1.5)
            text = logtext()
            if p.returncode in (130, -15):
                rc = "signalled"
            elif p.returncode == -9:
                rc = "killed"
            else:
                rc = "rc=%d" % p.returncode
            key = "close FAKEWID-" + args[1]
            closed = key in text
            after = closed and "row-exit" in text and text.index("row-exit") < text.index(key)
            results.append((rc, closed, after))
            continue
        if mode == "kill-in-open":
            p = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            log = os.path.join(root, "fake-spark-window.log")

            def opentext():
                return open(log).read() if os.path.exists(log) else ""

            deadline = time.time() + 30
            while time.time() < deadline and "open " not in opentext():
                time.sleep(0.05)
            os.kill(p.pid, signal.SIGKILL)
            p.communicate(timeout=60)
            key = "close FAKEWID-" + args[1]
            deadline = time.time() + 30
            while time.time() < deadline and key not in opentext():
                time.sleep(0.05)
            time.sleep(1.5)
            text = opentext()
            rc = "killed" if p.returncode == -9 else "rc=%d" % p.returncode
            results.append((rc, key in text, "row-start" in text))
            continue
        if mode == "om-closer-gone":
            # the closer (a child that made itself a session leader) is killed during a row:
            # nothing can close the window, and the successor must say so (review N2)
            if is_sh:
                results.append(None)
                continue
            p = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            log = os.path.join(root, "fake-spark-window.log")
            deadline = time.time() + 30
            while time.time() < deadline and "row-start" not in (open(log).read() if os.path.exists(log) else ""):
                time.sleep(0.05)
            closer = []
            for d in os.listdir("/proc"):
                if not d.isdigit():
                    continue
                try:
                    st = open("/proc/%s/stat" % d).read()
                except OSError:
                    continue
                f = st[st.rindex(")") + 2:].split()
                if int(f[1]) == p.pid and int(f[3]) == int(d):
                    closer.append(int(d))
            for c in closer:
                os.kill(c, signal.SIGKILL)
            so, se = p.communicate(timeout=120)
            text = open(log).read() if os.path.exists(log) else ""
            wt = os.path.join(root, "evidence/device-window", args[1], "window.txt")
            said = "closer is gone; window FAKEWID-%s was not closed" % args[1]
            results.append((len(closer), said in se.decode(),
                            os.path.exists(wt) and said in open(wt).read(), "close " in text))
            continue
        if mode == "om-refuse-env":
            if is_sh:
                results.append(None)
                continue
            cp = subprocess.run(argv, env=env, capture_output=True, timeout=120)
            log = os.path.join(root, "fake-spark-window.log")
            ev = os.path.join(root, "evidence/device-window", args[1])
            err = cp.stderr.decode()
            said = "execprog packet" in err or "longer than 65535 bytes" in err
            results.append((cp.returncode, cp.stdout == b"", said, os.path.exists(log), os.path.exists(ev)))
            continue
        if mode == "om-badwid":
            if is_sh:
                results.append(None)
                continue
            cp = subprocess.run(argv, env=env, capture_output=True, timeout=120)
            log = os.path.join(root, "fake-spark-window.log")
            text = open(log).read() if os.path.exists(log) else ""
            ev = os.path.join(root, "evidence/device-window", args[1])
            rows = sorted(f for f in os.listdir(ev) if re.match(r"\d\d-", f)) if os.path.isdir(ev) else []
            results.append((cp.returncode, "printed no usable window id" in cp.stderr.decode(),
                            "close" in text, rows))
            continue
        cp = subprocess.run(argv, env=env, capture_output=True, timeout=120)
        so = norm(cp.stdout.decode(), root, is_sh)
        se = norm(cp.stderr.decode(), root, is_sh)
        snap = snapshot(root, args[1] if len(args) > 1 else "", prog) if mode == "device" else {}
        results.append((cp.returncode, so, se, snap))
    a, b = results
    if mode == "om-closer-gone":
        return b == (1, True, True, False), "om=%s" % (b,)
    if mode == "om-badwid":
        # the shell script took any output of `spark-window open` as the id; the successor
        # refuses (exit 3), runs no row and closes nothing
        return b == (3, True, False, []), "om=%s" % (b,)
    if mode == "om-refuse-env":
        # refused before anything was printed, opened or created
        return b == (3, True, True, False, False), "om=%s" % (b,)
    if mode == "kill-in-open":
        # the shell's trap never runs on kill -9: the window is left to its lease; the
        # successor's closer closes it after the open exited; no row runs in either
        ok = a == ("killed", False, False) and b == ("killed", True, False)
        return ok, "sh=%s om=%s" % (a, b)
    if mode == "signal":
        ok = a == b and a[1]
        return ok, "sh=%s om=%s" % (a, b)
    if mode == "parent-term":
        ok = a == b == ("signalled", True, True)
        return ok, "sh=%s om=%s" % (a, b)
    if mode == "parent-kill":
        ok = a == ("killed", False, False) and b == ("killed", True, True)
        return ok, "sh=%s om=%s" % (a, b)
    if name in RC_ONLY:
        ok = a[0] == b[0] and a[1] == b[1] and a[3] == b[3]
    else:
        ok = a == b
    detail = ""
    if not ok:
        for label, x, y in (("rc", a[0], b[0]), ("stdout", a[1], b[1]), ("stderr", a[2], b[2])):
            if x != y:
                detail += "\n  %s sh=%r\n  %s om=%r" % (label, x, label, y)
        for key in sorted(set(a[3]) | set(b[3])):
            if a[3].get(key) != b[3].get(key):
                detail += "\n  file %s\n   sh=%r\n   om=%r" % (key, a[3].get(key), b[3].get(key))
    return ok, detail


def main():
    if len(sys.argv) != 4 or os.path.exists(sys.argv[3]):
        print("usage: compare.py OLD_SH NEW_BIN SCRATCH; SCRATCH must not exist", file=sys.stderr)
        return 2
    old_sh, new_bin, scratch = (os.path.abspath(a) for a in sys.argv[1:])
    roots = {True: os.path.join(scratch, "sh"), False: os.path.join(scratch, "om")}
    progs = {True: build_tree(roots[True], old_sh, True), False: build_tree(roots[False], new_bin, False)}
    dry = {"CUDA_VISIBLE_DEVICES": "", "PYTHON": "@T/bin/python-torch"}
    dev = {"PYTHON": "@T/bin/python-torch"}

    def rm_torchlib(root):
        p = os.path.join(root, "attach/torch/libcudapp_attach.so")
        if os.path.exists(p):
            os.remove(p)

    def put_torchlib(root):
        put(os.path.join(root, "attach/torch/libcudapp_attach.so"), "fake torch lib\n")

    def rm_conf_build(root):
        shutil.rmtree(os.path.join(root, "conformance/build"), ignore_errors=True)
        log = os.path.join(root, "fake-spark-window.log")
        if os.path.exists(log):
            os.remove(log)

    cases = [
        # the eight refusal controls
        ("refuse-no-ledger", [], {}, "plain", None),
        ("refuse-ledger-needs-id", ["--ledger"], {}, "plain", None),
        ("refuse-ledger-chars", ["--ledger", "a/b"], {}, "plain", None),
        ("refuse-unknown-arg", ["--ledger", "X", "--bogus"], {}, "plain", None),
        ("refuse-pairs-not-integer", ["--ledger", "X", "--pairs", "5x"], {}, "plain", None),
        ("refuse-pairs-lt-5", ["--ledger", "X", "--pairs", "4"], {}, "plain", None),
        ("refuse-dry-cvd-unset", ["--ledger", "X", "--dry-run"], {"PYTHON": "@T/bin/python-torch"}, "plain", None),
        ("refuse-dry-in-window", ["--ledger", "X", "--dry-run"], dict(dry, SPARK_WINDOW="W1"), "plain", None),
        ("refuse-dry-cvd-huge", ["--ledger", "X", "--dry-run"], dict(dry, CUDA_VISIBLE_DEVICES="0" * 5000), "plain", None),
        ("refuse-dry-in-window-huge", ["--ledger", "X", "--dry-run"], dict(dry, SPARK_WINDOW="W" * 5000), "plain", None),
        # more refusals
        ("refuse-dry-cvd-nonempty", ["--ledger", "X", "--dry-run"], dict(dry, CUDA_VISIBLE_DEVICES="0"), "plain", None),
        ("refuse-pairs-empty", ["--ledger", "X", "--pairs", ""], {}, "plain", None),
        ("refuse-env-pairs-lt-5", ["--ledger", "X", "--dry-run"], dict(dry, PAIRS="3"), "plain", None),
        ("refuse-ledger-empty", ["--ledger", ""], {}, "plain", None),
        ("refuse-ledger-space", ["--ledger", "a b"], {}, "plain", None),
        ("pairs-no-value", ["--ledger", "X", "--pairs"], {}, "plain", None),
        ("dry-home-unset", ["--ledger", "X", "--dry-run"], dict(dry, HOME=None), "plain", None),
        # dry-run plans
        ("dry-pass", ["--ledger", "L1", "--dry-run"], dry, "plain", None),
        ("dry-pass-pairs-07", ["--dry-run", "--pairs", "07", "--ledger", "L1"], dry, "plain", None),
        ("dry-pass-env-pairs", ["--ledger", "L.1-a_b", "--dry-run"], dict(dry, PAIRS="6"), "plain", None),
        ("dry-pass-last-ledger-wins", ["--ledger", "A", "--ledger", "B", "--dry-run"], dry, "plain", None),
        ("dry-pass-maxpy", ["--ledger", "L1", "--dry-run"], dict(dry, MAXPY="@T/bin/python-torch"), "plain", None),
        ("dry-incomplete-maxpy", ["--ledger", "L1", "--dry-run"], dict(dry, MAXPY="@T/nope"), "plain", None),
        ("dry-incomplete-no-torch", ["--ledger", "L1", "--dry-run"], dict(dry, PYTHON="@T/bin/python-notorch"), "plain", None),
        ("dry-incomplete-python-missing", ["--ledger", "L1", "--dry-run"], dict(dry, PYTHON="no-such-python-x"), "plain", None),
        ("dry-python-unset", ["--ledger", "L1", "--dry-run"], dict(dry, PYTHON=None), "plain", None),
        ("dry-incomplete-cubin-dir", ["--ledger", "L1", "--dry-run"], dict(dry, CUBIN_DIR="@T/nowhere"), "plain", None),
        ("dry-incomplete-torchlib", ["--ledger", "L1", "--dry-run"], dict(dry, CUDAPP_TORCH_LIB="@T/none.so"), "plain", None),
        ("dry-incomplete-cudapp", ["--ledger", "L1", "--dry-run"], dict(dry, CUDAPP="@T/nocudapp"), "plain", None),
        ("dry-incomplete-torchlib-removed", ["--ledger", "L1", "--dry-run"], dry, "plain", rm_torchlib),
        # device mode under the fake spark-window
        ("device-pass", ["--ledger", "D1"], dev, "device", put_torchlib),
        ("dry-exists", ["--ledger", "D1", "--dry-run"], dry, "plain", None),
        ("device-exists", ["--ledger", "D1"], dev, "device", None),
        ("device-pass-pairs-6", ["--ledger", "D2", "--pairs", "6"], dev, "device", rm_conf_build),
        ("device-row-fails", ["--ledger", "D3"], dict(dev, FAKE_LOAD_RC="3"), "device", rm_conf_build),
        ("device-in-window", ["--ledger", "D4"], dict(dev, SPARK_WINDOW="OUTER-7"), "device", rm_conf_build),
        ("device-open-fails", ["--ledger", "D5"], dict(dev, FAKE_OPEN_FAIL="1"), "device", rm_conf_build),
        ("device-no-cubins", ["--ledger", "D6"], dict(dev, CUBIN_DIR="@T/nowhere"), "device", rm_conf_build),
        ("device-python-missing", ["--ledger", "D7"], dict(dev, PYTHON="no-such-python-x"), "device", rm_conf_build),
        ("device-no-cudapp-git", ["--ledger", "D8"], dict(dev, CUDAPP="@T/nocudapp", CUBIN_DIR="@T/cudapp/build/window-cubins"), "device", rm_conf_build),
        ("device-signal-closes", ["--ledger", "D9"], dict(dev, FAKE_SLEEP="30"), "signal", rm_conf_build),
        ("device-parent-term", ["--ledger", "D10"], dict(dev, FAKE_SLEEP="3"), "parent-term", rm_conf_build),
        ("device-parent-kill", ["--ledger", "D11"], dict(dev, FAKE_SLEEP="3"), "parent-kill", rm_conf_build),
        ("om-closer-gone", ["--ledger", "D40"], dict(dev, FAKE_SLEEP="3"), "om-closer-gone", rm_conf_build),
        ("refuse-unknown-arg-huge", ["--ledger", "X", "u" * 70000], {}, "plain", None),
        ("om-refuse-wid-chars", ["--ledger", "D12"], dict(dev, FAKE_WID="a/b"), "om-badwid", rm_conf_build),
        ("om-refuse-wid-empty", ["--ledger", "D13"], dict(dev, FAKE_WID=""), "om-badwid", rm_conf_build),
        ("om-refuse-wid-long", ["--ledger", "D14"], dict(dev, FAKE_WID="w" * 5000), "om-badwid", rm_conf_build),
        ("om-refuse-wid-huge", ["--ledger", "D15"], dict(dev, FAKE_WID_BIG="1"), "om-badwid", rm_conf_build),
        ("device-kill-in-open", ["--ledger", "D16"], dict(dev, FAKE_OPEN_SLEEP="2"), "kill-in-open", rm_conf_build),
        ("om-refuse-env-entry", ["--ledger", "D17"], dict(dev, BIGVAR="v" * 70000), "om-refuse-env", rm_conf_build),
        ("om-refuse-env-packet", ["--ledger", "D18"], dict(dev, **{"BIG%02d" % i: "v" * 4000 for i in range(20)}), "om-refuse-env", rm_conf_build),
        ("om-refuse-env-packet-dry", ["--ledger", "D19", "--dry-run"], dict(dry, **{"BIG%02d" % i: "v" * 4000 for i in range(20)}), "om-refuse-env", rm_conf_build),
    ]
    fails = 0
    for name, args, extra, mode, pre in cases:
        ok, detail = run_case(name, args, extra, roots, progs, mode, pre)
        print("%s %s%s" % ("SAME" if ok else "DIFF", name, "" if ok else detail))
        if not ok:
            fails += 1
    if fails:
        print("COMPARE FAIL cases=%d differ=%d" % (len(cases), fails))
        return 1
    print("COMPARE PASS cases=%d" % len(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
