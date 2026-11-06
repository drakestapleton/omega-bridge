#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Qualify explicit CUDApp portable/native compositions; no production implementation lives here.

Run this entire test under the device-free bwrap wrapper documented in NATIVE-ABI.md.
The three portable allocator roots become separate OM2 inputs by an exact `om2\n` prefix;
CoreUtil's already-composed OM2 roots are copied unchanged. Source/input hashes are recorded.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def run(out, args, *, binary=False, expected=0, **kwargs):
    args = [str(a) for a in args]
    print('+', shlex.join(args), flush=True)
    p = subprocess.run(args, capture_output=True, **kwargs)
    with (out / 'commands.log').open('ab') as log:
        log.write((shlex.join(args) + f'\nrc {p.returncode}\n').encode())
        log.write(b'stdout_hex ' + p.stdout.hex().encode() + b'\n' if binary else p.stdout)
        log.write(p.stderr + b'\n')
    assert p.returncode == expected, (args, p.returncode, expected, p.stdout, p.stderr)
    return p.stdout


def generate(out, regalloc, core, target, api=None):
    out.mkdir(parents=True, exist_ok=True)
    inputs = out / 'sources'
    inputs.mkdir(exist_ok=True)
    records = []
    units = []
    groups = [
        (regalloc / 'om/codegen', ('regalloc.om', 'regalloc_ir.om', 'regalloc_live.om'), b'om2\n'),
        (core / 'om/core', ('native.om', 'cubin.om', 'ampere.om'), b''),
    ]
    if api is not None:
        groups.append((api / 'om/components', ('api_policy.om', 'api_mm_plan.om'), b'om2\n'))
    for parent, names, prefix in groups:
        for name in names:
            source = parent / name
            portable = source.read_bytes()
            if prefix:
                assert b'om2' not in portable.splitlines(), source
            else:
                assert b'om2' in portable.splitlines(), source
            native = prefix + portable
            dest = inputs / name
            dest.write_bytes(native)
            records.append({'source': str(source),
                            'source_sha256': hashlib.sha256(portable).hexdigest(),
                            'input_sha256': hashlib.sha256(native).hexdigest(),
                            'prefix': prefix.decode()})
            units.append(dest)
    (out / 'sources.json').write_text(json.dumps(records, indent=2) + '\n')
    for mode in ('freestanding', 'hosted'):
        command = [ROOT / 'tools/native', '--target', target]
        if mode == 'freestanding':
            command.append('--freestanding')
        run(out, [*command, out / mode, *units])
    return units


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--regalloc', type=Path, required=True)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--api', type=Path, help='also qualify actual policy/mm; actual at must refuse private f32')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--target', choices=('aarch64linux', 'x86linux'), default='aarch64linux')
    args = parser.parse_args()
    out = args.out.resolve()
    units = generate(out, args.regalloc.resolve(), args.core.resolve(), args.target,
                     args.api.resolve() if args.api else None)
    cc = shlex.split(os.environ.get('CC', 'cc'))
    nm = shlex.split(os.environ.get('NM', 'nm'))
    readelf = shlex.split(os.environ.get('READELF', 'readelf'))
    runner = shlex.split(os.environ.get('FREEST_RUNNER', ''))
    free = out / 'freestanding'
    host = out / 'hosted'
    flags = ['-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-ffreestanding', '-fno-builtin', '-fno-stack-protector']
    if args.api:
        flags.append('-DOMEGA_AGGREGATE_API_PLAN=1')
    reloc = out / 'freestanding.o'
    run(out, [*cc, '-r', '-nostdlib', free / 'omega_native.o',
              free / 'omega_api_defs.o', '-o', reloc])
    imports = run(out, [*nm, '-u', reloc]).splitlines()
    assert all(line.split()[-1] == b'_GLOBAL_OFFSET_TABLE_' for line in imports), imports
    source = ROOT / 'tests/native/freestanding/aggregate.c'
    bare = out / 'bare'
    run(out, [*cc, *flags, '-DOMEGA_AGGREGATE_BARE=1', '-I', free,
              source, reloc, '-nostdlib', '-static', '-no-pie', '-Wl,-e,_start', '-o', bare])
    assert not run(out, [*nm, '-u', bare]).strip(), 'bare ELF imports'
    assert b'INTERP' not in run(out, [*readelf, '-lW', bare]), 'bare ELF interpreter'
    sections = run(out, [*readelf, '-SW', bare])
    assert b'.tdata' not in sections and b'.tbss' not in sections, 'bare ELF TLS'
    observed = run(out, [*runner, bare], binary=True)
    assert observed, 'bare caller produced no differential bytes'
    (out / 'bare.bin').write_bytes(observed)
    hosted = out / 'hosted-caller'
    run(out, [*cc, *flags, '-I', host, source, '-L', host,
              '-Wl,-rpath,' + str(host), '-lomega_native', '-o', hosted])
    reference = run(out, [*runner, hosted], binary=True)
    (out / 'hosted.bin').write_bytes(reference)
    assert observed == reference, 'aggregate hosted/freestanding differential'
    # The caller's wrong expected transport result must fail under the same bare link.
    wrong = out / 'wrong'
    run(out, [*cc, *flags, '-DOMEGA_AGGREGATE_BARE=1', '-DOMEGA_AGGREGATE_WRONG=1',
              '-I', free, source, reloc, '-nostdlib', '-static', '-no-pie', '-Wl,-e,_start',
              '-o', wrong])
    assert not run(out, [*runner, wrong], expected=90), 'wrong-result control wrote stdout'
    if args.api:
        for name, target, before, after, expected in (
            ('policy-rem', 'api_policy.om', b'ne rem b 128 0', b'eq rem b 128 0', 14),
            ('mm-view', 'api_mm_plan.om', b'put a 8 m\n', b'put a 8 add m 1\n', 15),
        ):
            work = out / ('mutant-' + name)
            work.mkdir(exist_ok=True)
            copies = []
            for unit in units:
                content = unit.read_bytes()
                if unit.name == target:
                    assert content.count(before) == 1, (name, 'mutation count')
                    content = content.replace(before, after)
                copy = work / unit.name
                copy.write_bytes(content)
                copies.append(copy)
            library = work / 'lib'
            run(out, [ROOT / 'tools/native', '--target', args.target, '--freestanding',
                      library, *copies])
            executable = work / 'bare'
            run(out, [*cc, *flags, '-DOMEGA_AGGREGATE_BARE=1', '-I', library, source,
                      library / 'omega_native.o', library / 'omega_api_defs.o',
                      '-nostdlib', '-static', '-no-pie', '-Wl,-e,_start', '-o', executable])
            assert not run(out, [*runner, executable], expected=expected), (name, 'stdout')
            print('PASS actual API source mutant', name, 'exits', expected)
    if args.api:
        at_source = args.api.resolve() / 'om/components/api_at_plan.om'
        original = at_source.read_bytes()
        assert b'om2' not in original.splitlines(), at_source
        at_input = b'om2\n' + original
        at_copy = out / 'refused-api-at.om'
        at_copy.write_bytes(at_input)
        (out / 'at-source.json').write_text(json.dumps({
            'source': str(at_source), 'source_sha256': hashlib.sha256(original).hexdigest(),
            'input_sha256': hashlib.sha256(at_input).hexdigest(), 'prefix': 'om2\n',
            'expected_refusal': 110}, indent=2) + '\n')
        run(out, [ROOT / 'tools/native', '--target', args.target, '--freestanding',
                  out / 'at-refused', at_copy], expected=110)
        assert not any((out / 'at-refused').glob('omega_*')), 'at refusal installed output'
    print('PASS aggregate bare ELF: no undefined symbols, interpreter, TLS or libc; hosted bytes identical')
    print('PASS allocator, IR, liveness, graph, private f64, padded NOP and CUBIN refusal; bad span untouched; wrong-result control exits 90')
    if args.api:
        print('PASS actual policy/mm views and rem without libc; short span untouched; whole at private-f32 refusal110; two source mutants caught')


if __name__ == '__main__':
    main()
