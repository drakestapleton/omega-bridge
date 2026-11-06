#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""CPU-only qualification of all three zero-initialized native span templates."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).resolve().parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'build/native-single-edit').resolve()
OUT.mkdir(parents=True, exist_ok=True)
CC = os.environ.get('CC', 'cc')
OLD = 'ombr_span sp[7];'
NEW = 'ombr_span sp[7] = {{0}};'

def run(args, expected=0):
    p = subprocess.run([str(x) for x in args], cwd=ROOT, capture_output=True)
    if p.returncode != expected:
        sys.stderr.buffer.write(p.stdout + p.stderr)
        raise RuntimeError(f'{args}: rc={p.returncode}, expected={expected}')
    return p

source = (FIX / 'oneedit.om').read_text()
assert source.count('om2\n') == 1 and source.count('export fn ') == 1
v1 = OUT / 'oneedit.om'
# OM1 has fixed-size views, not the OM2 dynamic '*' view.
v1.write_text(source.replace('om2\n', '', 1).replace('export fn ', 'fn ', 1)
              .replace('edit uchar *', 'edit uchar 3', 1)
              .replace('ret long len b', 'ret long 3', 1))
profiles = [
    ('v1', v1, False, 1, False),
    ('v2', FIX / 'oneedit.om', False, 1, False),
    ('v2-device', FIX / 'dev/onehost.om', True, 4, False),
    ('v2-context', FIX / 'dev/onehost.om', True, 4, True),
]
for name, unit, host, count, context in profiles:
    directory = OUT / name
    run(['tools/native', *(['--host'] if host else []), directory, unit])
    text = (directory / 'omega_native.c').read_text()
    assert text.count(NEW) == count and OLD not in text, name + ' declaration count'
    caller = directory / 'singleedit'
    flags = ['-DSINGLE_OM1'] if name == 'v1' else []
    if context:
        flags.append('-DSINGLE_DEVICE')
    run([CC, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', *flags,
         '-I' + str(directory), FIX / 'singleedit.c', '-L' + str(directory),
         '-Wl,-rpath,' + str(directory), '-lomega_native', '-o', caller])
    print(run([caller]).stdout.decode(), end='')
    print(f'PASS {name}: exact zero-init declarations={count}')

# Revert only the pure-v2 declaration. GCC13.3 must reproduce this reported
# false-positive warning, not an arbitrary compiler/link/launch failure.
directory = OUT / 'v2'
text = (directory / 'omega_native.c').read_text()
assert text.count(NEW) == 1
mutant = directory / 'uninitialized.c'
mutant.write_text(text.replace(NEW, OLD))
p = run([CC, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
         '-Wno-unused-variable', '-fPIC', '-shared', '-pthread', mutant,
         '-o', directory / 'uninitialized.so'], expected=1)
assert b'maybe-uninitialized' in p.stderr and b'sp[1].lo' in p.stderr, p.stderr
(directory / 'uninitialized.stderr').write_bytes(p.stderr)
print('PASS single-edit warning mutant: GCC refuses sp[1].lo with maybe-uninitialized, rc=1')
print('SINGLE-EDIT PASS (v1, v2, device-default, device-context; four declaration counts; GCC warning mutant)')
