#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""CPU-only device-word qualification. No NVIDIA device or GPU runtime is opened."""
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
    p = subprocess.run([str(x) for x in args], cwd=ROOT, capture_output=True, text=True, encoding='latin1', **kw)
    if p.returncode != expected:
        print(p.stdout, p.stderr, file=sys.stderr)
        raise RuntimeError(f'{args}: rc={p.returncode}, expected {expected}')
    return p

# Green C reference / Omega differential and ordered-store observation by another thread.
run(['tools/native', '--host', OUT / 'good', FIX / 'hdev.om'])

def caller(directory):
    exe = directory / 'dcall'
    run([os.environ.get('CC', 'cc'), '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
         '-pthread', '-I' + str(directory), FIX / 'dcall.c', '-L' + str(directory),
         '-Wl,-rpath,' + str(directory), '-lomega_native', '-o', exe])
    return exe

print(run([caller(OUT / 'good')], timeout=30).stdout, end='')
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

# The fixed-address words remain refused, even with the host grant.
for word, expression in [('maphold', 'maphold 65536 4096'), ('mapbind', 'mapbind h neg int 1 0 3')]:
    source = OUT / (word + '.om')
    source.write_text('om2\nexport fn test h long to long\nret ' + expression + '\nend\n')
    p = run([os.environ['OMEGA_NATIVE_OMC2']], input=source.read_text(), expected=9)
    assert 'error 9' in p.stderr
    print('PASS fixed-address negative control ' + word)

# An emitted-runtime mutant, not an Omega implementation: removing entry 31 must be caught
# by exactly the same C differential, in an isolated process (no core dump).
mutant = OUT / 'mutant'
mutant.mkdir(exist_ok=True)
c = (OUT / 'good/omega_native.c').read_text()
needle = 'ombr_no_entry, ombr_maps }};'
assert c.count(needle) == 1
(mutant / 'omega_native.c').write_text(c.replace(needle, 'ombr_no_entry, ombr_no_entry }};'))
(mutant / 'omega_native.h').write_bytes((OUT / 'good/omega_native.h').read_bytes())
# Keep the unused table referenced to make -Werror distinguish behavior from build failure.
run([os.environ.get('CC', 'cc'), '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
     '-Wno-unused-variable', '-fPIC', '-shared', '-pthread', mutant / 'omega_native.c',
     '-o', mutant / 'libomega_native.so'])
p = subprocess.run([str(caller(mutant))], cwd=ROOT, capture_output=True, timeout=30)
assert p.returncode != 0, 'entry-31 mutant survived'
print('PASS entry-31-removed mutant killed rc=' + str(p.returncode))
print('NATIVE-DEVICE-QUAL PASS (13 word controls, 2 fixed-address refusals, 1 mutant; chip NOT_RUN)')
