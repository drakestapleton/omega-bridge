#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Run the unchanged AArch64 fake-device C fixtures on x86 under pinned QEMU.
No NVIDIA devices are opened. Instruction controls do not model WC reordering.
"""
import hashlib
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / 'tests/native/v2/dev'
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build/native-x86-device').resolve()
OUT.mkdir(parents=True, exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
CC = os.environ.get('X86_CC', 'x86_64-linux-gnu-gcc')
OMC = Path(os.environ['OMEGA_NATIVE_X86_OMC']).resolve()
QEMU = os.environ['QEMU_X86_64']
SYSROOT = os.environ.get('X86_SYSROOT', '/usr/x86_64-linux-gnu')
ENV = dict(os.environ, CC=CC)
serial = 0


def run(args, expected=0, **kw):
    global serial
    p = subprocess.run([str(x) for x in args], cwd=ROOT, capture_output=True, env=ENV, **kw)
    serial += 1
    (OUT / ('%04d.log' % serial)).write_bytes(
        ('COMMAND ' + ' '.join(str(x) for x in args) + '\nRC ' + str(p.returncode) + '\n').encode()
        + p.stdout + b'\nSTDERR\n' + p.stderr)
    if expected is not None and p.returncode != expected:
        raise RuntimeError(f'{args}: rc={p.returncode}, expected={expected}; log {serial:04d}')
    return p


def guest(exe, expected=0):
    return run([QEMU, '-L', SYSROOT, exe], expected, timeout=45)


def library(name, text):
    d = OUT / name
    d.mkdir(exist_ok=True)
    (d / 'omega_native.c').write_text(text)
    (d / 'omega_native.h').write_bytes((OUT / 'good/omega_native.h').read_bytes())
    run([CC, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-unused-variable',
         '-fPIC', '-shared', '-pthread', d / 'omega_native.c', '-o', d / 'libomega_native.so'])
    return d


def caller(d, name):
    source = FIX / (name + '.c') if name != 'failed-cleanup' else Path(__file__).with_name(name + '.c')
    exe = d / name
    oracle = ['-DOMEGA_AIEN_QEMU10_ORACLE'] if name == 'aien' else []
    run([CC, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', *oracle, '-I' + str(d),
         source, '-L' + str(d), '-Wl,-rpath,' + str(d), '-lomega_native', '-o', exe])
    return exe


assert b'10.0.14' in run([QEMU, '--version']).stdout.splitlines()[0], 'QEMU oracle version'
print('QEMU sha256=' + hashlib.sha256(Path(shutil.which(QEMU)).read_bytes()).hexdigest())
print(run([CC, '--version']).stdout.decode().splitlines()[0])
run(['tools/native', '--host', '--target', 'x86linux', OUT / 'good', FIX / 'hdev.om'])
for name in ['dcall', 'context', 'context-ro']:
    print(guest(caller(OUT / 'good', name)).stdout.decode(), end='')
aien = run([QEMU, '-strace', '-L', SYSROOT, caller(OUT / 'good', 'aien')], timeout=45)
for request in ['80704110', 'c0304121', 'c0184122', 'c0484123', 'c0184124']:
    assert aien.stderr.count(('ioctl(-1,0x' + request + ',').encode()) == 2, request + ' ioctl traversal count'
assert aien.stderr.count(b'ioctl(-1,') == 10, 'short/long count reached ioctl'
print(aien.stdout.decode(), end='')
print('PASS ten exact QEMU ioctl traversals; invalid counts trap before ioctl')

multi = OUT / 'multi'
run(['tools/native', '--host', '--target', 'x86linux', multi,
     *[FIX / name for name in ['ctxnew.om', 'ctxput.om', 'ctxget.om']]])
assert (multi / 'omega_native.c').read_text().count('uint32_t omega_native_context_create(') == 1
print(guest(caller(multi, 'multi')).stdout.decode(), end='')
assert run([multi / 'work/native-gen', 'c', 'x86linux'], 110,
           input=(multi / 'work/units.in').read_bytes()).stdout == b''
print('PASS three-unit context library has one context API and refuses no-host mode')

pin = hashlib.sha256(OMC.read_bytes()).hexdigest()
print('COMPILER sha256=' + pin)
packed = (OUT / 'good/work/units.in').read_bytes()
gen = OUT / 'good/work/native-gen'
assert packed.count(pin.encode()) == 1
assert run([gen, 'c', 'x86host'], 110, input=packed.replace(pin.encode(), b'0' * 64)).stdout == b''
print('PASS incompatible mapping-compiler format refused')

reserved = OUT / 'reserved.om'
reserved.write_text('om2\nexport fn ctx_anon to long\nret mapnew neg int 1 0 4096 3 34\nend\n')
run(['tools/native', '--host', '--target', 'x86linux', OUT / 'reserved', reserved], 110)
assert not (OUT / 'reserved/libomega_native.so').exists()
print('PASS context-export namespace collision refused')
run(['tools/native', '--host', '--target', 'x86linux', '--freestanding',
     OUT / 'freestanding', FIX / 'hdev.om'], 110)
assert not (OUT / 'freestanding').exists()
print('PASS hosted freestanding combination refused before output')
words = {
    'monons': 'monons', 'realns': 'realns', 'sleepns': 'sleepns long 1000',
    'devctl': 'devctl int h uint 21531 b 0 4',
    'mapnew': 'mapnew neg int 1 0 4096 3 34', 'mapdrop': 'mapdrop h',
    'mapread': 'mapread h 0 b 0 4', 'mapwrite': 'mapwrite h 0 b 0 4',
    'devcall': 'devcall int h uint 3223340587 hd 0 32 b 0 16',
    'uvmctl': 'uvmctl int h uint 75 b 0 8', 'mapaddr': 'mapaddr h',
    'mapget': 'mapget h 0 4', 'mapset': 'mapset h 0 4 1',
    'maphold': 'maphold 65536 4096', 'mapbind': 'mapbind h neg int 1 0 3',
}


def frame(source, code):
    return source + b'\0' + ('%08d' % len(code)).encode() + code + b'omega-unit hdev ' + pin.encode() + b'\n'


for word, expression in words.items():
    source = ('om2\nexport fn test h long to long\nb = new uchar 48 0\nhd = new uchar 32 0\n'
              'ret long ' + expression + '\nend\n').encode()
    code = run([OMC], input=b'target x86linux\n' + source).stdout
    assert run([gen, 'c', 'x86linux'], 110, input=frame(source, code)).stdout == b''
    print('PASS no-host negative control ' + word)
c = (OUT / 'good/omega_native.c').read_text()
for name, before, after, fixture in [
    ('entry31', 'ombr_no_entry, ombr_maps }};', 'ombr_no_entry, ombr_no_entry }};', 'dcall'),
    ('context-generation', 'c->maps[1] = id << 26;', 'c->maps[1] = UINT64_C(1) << 26;', 'context'),
    ('live-destroy', 'if (c->maps[4 + i * 4] != 0)', 'if (0)', 'context'),
    ('readonly-dispatch', 'if (mprotect(rt, sizeof *rt, PROT_READ) != 0)', 'if (0)', 'context-ro'),
]:
    assert c.count(before) == 1, name + ' site'
    p = guest(caller(library(name, c.replace(before, after)), fixture), None)
    assert p.returncode != 0, name + ' survived'
    print('PASS ' + name + ' mutant killed rc=' + str(p.returncode))

src = Path(os.environ.get('OMEGA_NATIVE_X86_SOURCE', OMC.parents[1] / 'omc/omc.om'))
compiler = src.read_text()
assert hashlib.sha256(run([OMC], input=compiler.encode()).stdout).hexdigest() == pin, 'source fixpoint'
unit = (FIX / 'hdev.om').read_bytes()
control = run([OMC], input=b'target x86linux\n' + unit).stdout
assert run([gen, 'c', 'x86host'], input=frame(unit, control)).stdout.decode() == c
assert control.count(b'\x0f\xae\xf0') == 11, 'five ordered accesses plus cpufence'


def emit(name, changed):
    binary = OUT / (name + '-omc')
    binary.write_bytes(run([OMC], input=changed.encode()).stdout)
    binary.chmod(0o700)
    code = run([binary], input=b'target x86linux\n' + unit).stdout
    text = run([gen, 'c', 'x86host'], input=frame(unit, code)).stdout.decode()
    return code, text


for name, before, after, fixture in [
    ('wrong-ioctl', 'xhcall 16\nxhdone dst x 0\nret\n', 'xhcall 39\nxhdone dst x 0\nret\n', 'dcall'),
    ('bind-ownership', 'xmem 139 0 13 24\nxrr 133 0 0\nxtrap 1 3\nxsp 1 32\n',
     'xmem 139 0 13 24\nxrr 133 0 0\nxsp 1 32\n', 'context'),
    ('context-capacity', 'xhcmp 0 4098\nxtrap 8 3\nxmem 139 0 13 16\n',
     'xhcmp 0 128\nxtrap 8 3\nxmem 139 0 13 16\n', 'context'),
    ('failed-bind-retirement', 'ximm 0 0\nxmem 137 0 13 0\nxmem 137 0 13 8\nxmem 137 0 13 24\n',
     'ximm 0 0\nxmem 137 0 13 8\nxmem 137 0 13 24\n', 'context'),
]:
    assert compiler.count(before) == 1, name + ' site'
    _, text = emit(name, compiler.replace(before, after))
    p = guest(caller(library(name, text), fixture), None)
    assert p.returncode != 0, name + ' survived'
    print('PASS ' + name + ' mutant killed rc=' + str(p.returncode))
before = 'xhs 2 get fr add x 22\nxhcmp 2 get fr add x 23\nxtrap 1 3\nxha x 4 7'
after = 'xhs 2 get fr add x 22\nxhcmp 2 get fr add x 23\nxha x 4 7'
assert compiler.count(before) == 1, 'ABI1 exact-length guard site'
_, text = emit('aien-length', compiler.replace(before, after))
p = guest(caller(library('aien-length', text), 'aien'), 42)
print('PASS ABI1 exact-length guard mutant killed at short-count assertion rc=42')

before = 'xb 15 174 240\nif eq w 4\nxhput 2 8 0 4\n'
assert compiler.count(before) == 1
code, _ = emit('missing-fence', compiler.replace(before, 'if eq w 4\nxhput 2 8 0 4\n'))
assert code.count(b'\x0f\xae\xf0') != 11, 'missing-fence mutant survived'
print('PASS missing-fence mutant killed by instruction oracle (not WC timing)')

# Force cleanup failure while retaining the real failed MAP_FIXED call. The positive
# control must quarantine the token; moving quarantine after cleanup must be detected.
retire = 'ximm 0 4\nxmem 137 0 13 24\n'
cleanup = 'xmem 139 7 4 0\nxmem 139 6 4 8\nxhcall 11\nxrr 133 0 0\nxtrap 1 3\n'
assert compiler.count(retire + cleanup) == 1
forced = compiler.replace(retire + cleanup, retire + cleanup.replace('xhcall 11', 'xhcall 39'))
_, text = emit('forced-cleanup', forced)
print(guest(caller(library('forced-cleanup', text), 'failed-cleanup')).stdout.decode(), end='')
read_guard = 'xhcmp 0 3\nxtrap 8 3\n'
assert forced.count(read_guard) == 2
_, text = emit('quarantine-read-guard', forced.replace(read_guard, ''))
p = guest(caller(library('quarantine-read-guard', text), 'failed-cleanup'), None)
assert p.returncode != 0, 'quarantine read-guard mutant survived'
print('PASS quarantine read-guard mutant killed rc=' + str(p.returncode))
_, text = emit('late-quarantine', forced.replace(retire + cleanup.replace('xhcall 11', 'xhcall 39'),
                                               cleanup.replace('xhcall 11', 'xhcall 39') + retire))
p = guest(caller(library('late-quarantine', text), 'failed-cleanup'), None)
assert p.returncode != 0, 'late-quarantine mutant survived'
print('PASS late-quarantine mutant killed rc=' + str(p.returncode))
print('NATIVE-X86-DEVICE EMULATED PASS shared fixtures, 15 word controls, 5 ABI1 controls, 3-unit context ABI, 12 mutants; native/driver/chip NOT_RUN')
