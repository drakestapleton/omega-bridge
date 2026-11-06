#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""CPU-only device-word qualification. No NVIDIA device or GPU runtime is opened."""
import hashlib
import os
from pathlib import Path
import resource
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
FIX = Path(__file__).resolve().parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build/native-device').resolve()
OUT.mkdir(parents=True, exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def run(args, expected=0, **kw):
    if isinstance(kw.get('input'), str):
        kw['input'] = kw['input'].encode('latin1')
    p = subprocess.run([str(x) for x in args], cwd=ROOT, capture_output=True, **kw)
    # ELF bytes must not pass through universal-newline translation.
    p.stdout = p.stdout.decode('latin1')
    p.stderr = p.stderr.decode('latin1')
    if p.returncode != expected:
        print(p.stdout, p.stderr, file=sys.stderr)
        raise RuntimeError(f'{args}: rc={p.returncode}, expected {expected}')
    return p

# Green C reference / Omega differential and ordered-store observation by another thread.
run(['tools/native', '--host', OUT / 'good', FIX / 'hdev.om'])

def caller(directory, source='dcall'):
    exe = directory / source
    run([os.environ.get('CC', 'cc'), '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
         '-pthread', '-I' + str(directory), FIX / (source + '.c'), '-L' + str(directory),
         '-Wl,-rpath,' + str(directory), '-lomega_native', '-o', exe])
    return exe

print(run([caller(OUT / 'good')], timeout=30).stdout, end='')
print(run([caller(OUT / 'good', 'aien')], timeout=30).stdout, end='')
print(run([caller(OUT / 'good', 'context')], timeout=30).stdout, end='')
print(run([caller(OUT / 'good', 'context-ro')], timeout=30).stdout, end='')
# One invocation must share a mapping runtime across separately compiled units.
multi_units = [FIX / name for name in ('ctxnew.om', 'ctxput.om', 'ctxget.om')]
run(['tools/native', '--host', OUT / 'multi', *multi_units])
multi_c = (OUT / 'multi/omega_native.c').read_text()
assert multi_c.count('uint32_t omega_native_context_create(') == 1
print(run([caller(OUT / 'multi', 'multi')], timeout=30).stdout, end='')
run(['tools/native', OUT / 'multi-no-host', *multi_units], expected=110)
assert not (OUT / 'multi-no-host/libomega_native.so').exists()
print('PASS three-unit library no-host refusal110; no library installed')
# Each newly admitted word must still fail closed without the explicit host grant.
# The old compiler is not silently substituted: the compiler identified by OMEGA_NATIVE_OMC2
# compiles each unit first; this catches an unsupported compiler before interpreting refusal.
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
for word, expression in words.items():
    source = OUT / (word + '.om')
    source.write_text('note SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception\n'
                      'om2\nexport fn test h long to long\n'
                      'b = new uchar 48 0\nhd = new uchar 32 0\nret long ' + expression + '\nend\n')
    run([os.environ['OMEGA_NATIVE_OMC2']], input=source.read_text())
    p = run(['tools/native', OUT / ('refuse-' + word), source], expected=110)
    assert not (OUT / ('refuse-' + word) / 'libomega_native.so').exists()
    print('PASS no-host negative control ' + word)

# The new header/13-slot-bit runtime must reject old/unknown compiler metadata.
pin = hashlib.sha256(Path(os.environ['OMEGA_NATIVE_OMC2']).read_bytes()).hexdigest()
packed = (OUT / 'good/work/units.in').read_bytes()
assert packed.count(pin.encode()) == 1
bad = packed.replace(pin.encode(), b'0' * 64)
gen = OUT / 'good/work/native-gen'
assert run([gen, 'c', 'host'], input=bad.decode('latin1'), expected=110).stdout == ''
print('PASS incompatible mapping-compiler format refused')
reserved = OUT / 'reserved.om'
reserved.write_text('om2\nexport fn ctx_anon to long\nret mapnew neg int 1 0 4096 3 34\nend\n')
run(['tools/native', '--host', OUT / 'reserved', reserved], expected=110)
assert not (OUT / 'reserved/libomega_native.so').exists()
print('PASS context-export namespace collision refused')

c = (OUT / 'good/omega_native.c').read_text()
header = (OUT / 'good/omega_native.h').read_bytes()

def library(name, text):
    directory = OUT / name
    directory.mkdir(exist_ok=True)
    (directory / 'omega_native.c').write_text(text)
    (directory / 'omega_native.h').write_bytes(header)
    run([os.environ.get('CC', 'cc'), '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
         '-Wno-unused-variable', '-fPIC', '-shared', '-pthread', directory / 'omega_native.c',
         '-o', directory / 'libomega_native.so'])
    return directory

def mutant_library(name, text, source):
    directory = library(name, text)
    p = subprocess.run([str(caller(directory, source))], cwd=ROOT, capture_output=True, timeout=30)
    assert p.returncode != 0, name + ' survived'
    print('PASS ' + name + ' killed rc=' + str(p.returncode))

runtime_mutants = [
    ('entry31', 'ombr_no_entry, ombr_maps }};', 'ombr_no_entry, ombr_no_entry }};', 'dcall'),
    ('context-generation', 'c->maps[1] = id << 26;', 'c->maps[1] = UINT64_C(1) << 26;', 'context'),
    ('live-destroy', 'if (c->maps[4 + i * 4] != 0)', 'if (0)', 'context'),
    ('readonly-dispatch', 'if (mprotect(rt, sizeof *rt, PROT_READ) != 0)', 'if (0)', 'context-ro'),
]
for name, before, after, source in runtime_mutants:
    assert c.count(before) == 1, name + ' mutation site'
    mutant_library(name, c.replace(before, after), source)

# Rebuild the exact source into the pinned fixpoint before changing a lowerer.
# Mutated code is deliberately framed with the original compiler metadata for
# this negative oracle only; production generation always hashes the compiler.
omc = Path(os.environ['OMEGA_NATIVE_OMC2']).resolve()
src = Path(os.environ.get('OMEGA_NATIVE_OMC2_SOURCE', omc.parents[1] / 'omc/omc.om'))
compiler_source = src.read_text()
baseline = run([omc], input=compiler_source).stdout.encode('latin1')
assert hashlib.sha256(baseline).hexdigest() == pin, 'mutation source is not the compiler fixpoint'
unit_source = (FIX / 'hdev.om').read_bytes()

def framed(code):
    return (unit_source + b'\0' + ('%08d' % len(code)).encode() + code
            + b'omega-unit hdev ' + pin.encode() + b'\n').decode('latin1')

def compiled_c(name, text):
    binary = OUT / (name + '-omc')
    binary.write_bytes(run([omc], input=text).stdout.encode('latin1'))
    binary.chmod(0o700)
    code = run([binary], input=unit_source.decode()).stdout.encode('latin1')
    return run([gen, 'c', 'host'], input=framed(code)).stdout

control_code = run([omc], input=unit_source.decode()).stdout.encode('latin1')
assert run([gen, 'c', 'host'], input=framed(control_code)).stdout == c
compiler_mutants = [
    ('bind-ownership', 'mload 15 11 3\nmimmed 4043309056 31 15 0\ntrapc 1 3\n',
     'mload 15 11 3\nmimmed 4043309056 31 15 0\n'),
    ('context-capacity', 'matconst 15 4098\ne3 3942645760 31 12 15\n',
     'matconst 15 128\ne3 3942645760 31 12 15\n'),
    ('handle-slot-bits', 'matconst 15 8191\n', 'matconst 15 255\n'),
    ('failed-bind-retirement', 'trapc 1 3\nmstore 31 11 0\nmstore 31 11 1\nmstore 31 11 3\n',
     'trapc 1 3\nmstore 31 11 1\nmstore 31 11 3\n'),
]
for name, before, after in compiler_mutants:
    assert compiler_source.count(before) == 1, name + ' mutation site'
    changed = compiled_c(name, compiler_source.replace(before, after))
    mutant_library(name, changed, 'context')
# Force only bind's cleanup syscall to return nonzero, while mapdrop's real
# munmap stays unchanged. This proves recovery rather than discarding ownership.
cleanup_site = 'mstore 15 11 3\nend\nhsys 215\nmimmed'
assert compiler_source.count(cleanup_site) == 1
forced = compiler_source.replace(cleanup_site, cleanup_site.replace('hsys 215', 'hsys 172'))
control = library('cleanup-failure', compiled_c('cleanup-failure', forced))
print(run([caller(control, 'cleanup')]).stdout, end='')
mark = 'matconst 15 4\nmstore 15 11 3\n'
assert forced.count(mark) == 1
mutant_library('quarantine-bind', compiled_c('quarantine-bind', forced.replace(mark,
               'matconst 15 0\nmstore 15 11 3\n')), 'cleanup')
guard = 'if eq get progmode 0 0\nmimmed 4043309056 31 15 3\ntrapc 8 3\nend\n'
assert forced.count(guard) == 2
mutant_library('quarantine-read', compiled_c('quarantine-read', forced.replace(guard, '')), 'cleanup')
# A function-mode ABI1 call must exercise the guard, not an oversized-view trap.
# Exit42 identifies its short-count assertion; a launch/exact-call failure is not a kill.
aien_guard = ('put fr add x 23 xhreq 166 x\ne = harray x 1\nt = alloc\n'
              'matconst t get fr add x 23\ne3 3942645760 31 get fr add x 22 t\ntrapc 1 3')
assert compiler_source.count(aien_guard) == 1
aien_changed = compiler_source.replace(aien_guard, aien_guard.removesuffix('\ntrapc 1 3'))
aien_mutant = library('aien-length', compiled_c('aien-length', aien_changed))
run([caller(aien_mutant, 'aien')], expected=42, timeout=30)
print('PASS aien-length mutant killed at short-count assertion rc=42')
print('NATIVE-DEVICE-QUAL PASS (15 word controls, 2 ABI controls, 5 ioctl controls, 3-unit shared-context fixture, cleanup-failure control, 11 mutants; chip NOT_RUN)')
