#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Private FP32 behind an integer-only native ABI, with no-libc differential and mutants."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil

from test_freestanding_aggregate import ROOT, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--target', choices=('aarch64linux', 'x86linux'), default='aarch64linux')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    unit = ROOT / 'tests/native/freestanding/f32.om'
    caller = ROOT / 'tests/native/freestanding/f32.c'
    records = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (unit, caller, Path(__file__).resolve(), ROOT / 'src/native.om', ROOT / 'tools/native')}
    (out / 'sources.json').write_text(json.dumps(records, indent=2) + '\n')
    cc = shlex.split(os.environ.get('CC', 'cc'))
    nm = shlex.split(os.environ.get('NM', 'nm'))
    readelf = shlex.split(os.environ.get('READELF', 'readelf'))
    runner = shlex.split(os.environ.get('FREEST_RUNNER', ''))
    flags = ['-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-Wmissing-prototypes',
             '-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-ffp-contract=off']
    free, hosted = out / 'freestanding', out / 'hosted'
    run(out, [ROOT / 'tools/native', '--target', args.target, '--freestanding', free, unit])
    run(out, [ROOT / 'tools/native', '--target', args.target, hosted, unit])
    reloc = out / 'freestanding.o'
    run(out, [*cc, '-r', '-nostdlib', free / 'omega_native.o', free / 'omega_api_defs.o', '-o', reloc])
    imports = run(out, [*nm, '-u', reloc]).splitlines()
    assert all(line.split()[-1] == b'_GLOBAL_OFFSET_TABLE_' for line in imports), imports
    bare = out / 'bare'
    run(out, [*cc, *flags, '-DOMEGA_F32_BARE=1', '-I', free, caller, reloc,
              '-nostdlib', '-static', '-no-pie', '-Wl,-e,_start', '-o', bare])
    assert not run(out, [*nm, '-u', bare]).strip(), 'bare FP32 runtime import'
    program_headers = run(out, [*readelf, '-l', bare])
    assert b'INTERP' not in program_headers and b'TLS' not in program_headers, program_headers
    actual = run(out, [*runner, bare], binary=True)
    reference = out / 'reference'
    run(out, [*cc, *flags, '-pthread', '-I', hosted, caller, '-L', hosted,
              '-Wl,-rpath,' + str(hosted), '-lomega_native', '-o', reference])
    expected = run(out, [*runner, reference], binary=True)
    (out / 'bare.bin').write_bytes(actual)
    (out / 'hosted.bin').write_bytes(expected)
    assert actual == expected, 'raw integer-ABI FP32 bytes differ from hosted output'
    wrong = out / 'wrong'
    run(out, [*cc, *flags, '-DOMEGA_F32_BARE=1', '-DOMEGA_F32_WRONG=1', '-I', free,
              caller, reloc, '-nostdlib', '-static', '-no-pie', '-Wl,-e,_start', '-o', wrong])
    assert not run(out, [*runner, wrong], expected=90), 'wrong-result control wrote output'
    source = unit.read_text()
    source_mutants = (
        ('addition', 'ret ulong bitcast uint add a b', 'ret ulong bitcast uint sub a b', 2),
        ('contracting', 'p = mul a b\nret ulong bitcast uint add p c',
         'p = mul f64 a f64 b\nret ulong bitcast uint f32 add p f64 c', 2),
        ('integer-nan-rewrite', 'ret ulong bitcast uint a\n',
         'if ne a a\nret ulong 2147483647\nend\nret ulong bitcast uint a\n', 3),
    )
    for name, old, new, status in source_mutants:
        assert source.count(old) == 1, (name, source.count(old))
        work = out / ('mutant-' + name)
        work.mkdir()
        changed = work / 'f32.om'
        changed.write_text(source.replace(old, new))
        lib = work / 'lib'
        run(out, [ROOT / 'tools/native', '--target', args.target, '--freestanding', lib, changed])
        executable = work / 'bare'
        run(out, [*cc, *flags, '-DOMEGA_F32_BARE=1', '-I', lib, caller,
                  lib / 'omega_native.o', lib / 'omega_api_defs.o', '-nostdlib', '-static',
                  '-no-pie', '-Wl,-e,_start', '-o', executable])
        assert not run(out, [*runner, executable], expected=status), (name, 'unexpected output')
        print(f'PASS FP32 {name} source mutant caught with exit {status}')
    generator = (ROOT / 'src/native.om').read_text()
    suffix = ('b = get inb add s 1\nif eq b 54\nif ne get inb add s 2 52\nret 0\nend\n'
              'else\nif ne b 51\nret 0\nend\nif ne get inb add s 2 50\nret 0\nend\nend')
    generator_mutants = (
        ('private-type', '|f64|f32|"', '|f64|"'),
        ('literal-suffix', suffix, 'if not and eq get inb add s 1 54 eq get inb add s 2 52\nret 0\nend'),
    )
    for name, old, new in generator_mutants:
        assert generator.count(old) == 1, (name, generator.count(old))
        tree = out / ('generator-' + name)
        (tree / 'tools').mkdir(parents=True)
        (tree / 'src').mkdir()
        shutil.copy2(ROOT / 'tools/native', tree / 'tools/native')
        (tree / 'src/native.om').write_text(generator.replace(old, new))
        lib = tree / 'refused'
        run(out, [tree / 'tools/native', '--target', args.target, '--freestanding', lib, unit], expected=110)
        assert not any(lib.glob('omega_*')), (name, 'refusal installed output')
        print(f'PASS FP32 {name} generator mutant caught with refusal110 and no installed output')
    compiler = Path(os.environ['OMEGA_NATIVE_X86_OMC' if args.target == 'x86linux'
                               else 'OMEGA_NATIVE_OMC2'])
    compiler_pin = hashlib.sha256(compiler.read_bytes()).hexdigest()
    generator_args = [free / 'work/native-gen', 'freest']
    if args.target == 'x86linux':
        generator_args.append('x86linux')
    refusals = {
        'f32-parameter': 'export fn rejected a f32 to ulong\nret ulong bitcast uint a\nend\n',
        'f64-parameter': 'export fn rejected a f64 to ulong\nret bitcast ulong a\nend\n',
        'f32-result': 'export fn rejected a ulong to f32\nret bitcast f32 uint a\nend\n',
        'f64-result': 'export fn rejected a ulong to f64\nret bitcast f64 a\nend\n',
        'f32-view': 'export fn rejected a view f32 4 to ulong\nret ulong bitcast uint get a 0\nend\n',
        'f64-view': 'export fn rejected a view f64 4 to ulong\nret bitcast ulong get a 0\nend\n',
        'f32-edit': 'export fn rejected a edit f32 4 to ulong\nret ulong bitcast uint get a 0\nend\n',
        'f64-edit': 'export fn rejected a edit f64 4 to ulong\nret bitcast ulong get a 0\nend\n',
        'f32-out': 'export fn rejected a out f32 4 to ulong\nput a 0 f32 0\nret 0\nend\n',
        'f64-out': 'export fn rejected a out f64 4 to ulong\nput a 0 f64 0\nret 0\nend\n',
        'f32-dynamic-view': 'export fn rejected a view f32 * to ulong\nret len a\nend\n',
        'f64-dynamic-view': 'export fn rejected a view f64 * to ulong\nret len a\nend\n',
        'f32-dynamic-edit': 'export fn rejected a edit f32 * to ulong\nret len a\nend\n',
        'f64-dynamic-edit': 'export fn rejected a edit f64 * to ulong\nret len a\nend\n',
    }
    assert len(refusals) == 14, 'public float refusal matrix changed'
    for name, body in refusals.items():
        work = out / ('refusal-' + name)
        work.mkdir()
        rejected = work / 'rejected.om'
        rejected.write_text('om2\n' + body)
        snapshot = rejected.read_bytes()
        compile_input = (b'target x86linux\n' if args.target == 'x86linux' else b'') + snapshot
        code = run(out, [compiler], input=compile_input, binary=True)
        assert code, (name, 'compiler emitted no code')
        frame = snapshot + b'\0' + f'{len(code):08d}'.encode() + code
        frame += f'omega-unit rejected {compiler_pin}\n'.encode()
        assert not run(out, generator_args, input=frame, expected=110), (name, 'generator emitted output')
        lib = work / 'lib'
        run(out, [ROOT / 'tools/native', '--target', args.target, '--freestanding', lib, rejected], expected=110)
        assert not any(lib.glob('omega_*')), (name, 'refusal installed output')
    # The pure compiler itself rejects function-mode host words before the bridge.
    # Reach the generator's independent whole-source guard with a scanner-only
    # frame: reuse clean code and metadata, never execute the mismatched frame.
    clean, separator, tail = (free / 'work/units.in').read_bytes().partition(b'\0')
    assert separator and clean == unit.read_bytes() and clean.endswith(b'\n')
    blocked = clean + b'fn hidden to ulong\nret ulong getuid\nend\n'
    (out / 'refused-host-helper.om').write_bytes(blocked)
    assert not run(out, generator_args,
                   input=blocked + b'\0' + tail, expected=110), 'host refusal emitted output'
    print('PASS FP32 scanner-only unused host helper refused110; deliberately reused clean frame code is never executed')
    print('PASS private FP32 integer ABI: non-NaNs bit-exact, NaN class only, raw integer outputs preserved; RNE/subnormal/non-contracting controls')
    print('PASS FP32 bare ELF: no undefined symbols, interpreter, TLS or libc; raw hosted bytes identical; three source and two generator mutants caught; 14 compiled public float interfaces and scanner-only host helper refused110')


if __name__ == '__main__':
    main()
