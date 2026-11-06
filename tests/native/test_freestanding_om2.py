#!/usr/bin/env python3
"""Pure OM-2 native binding: array/out transport, private f32/f64, strict no-libc imports,
hosted differentials, bounded declaration scanning, and attributed runtime/refusal mutants."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[2]
ALLOWED = {'_GLOBAL_OFFSET_TABLE_'}
UNITS = (ROOT / 'tests/native/v2/sha256-om2.om', ROOT / 'tests/native/v2/fsout.om',
         ROOT / 'tests/native/freestanding/f64.om')
# FIPS 180-2/180-4 examples: empty, "abc", the 448-bit message, and 1,000,000 'a'.
WANT = {
    'empty': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'abc': 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    '448': '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1',
    'million': 'cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0',
}
# What the caller prints with the copy-back dropped: its 0xa5 pre-call fill, unchanged.
MUTANT = {name: 'a5' * 32 for name in WANT}


def run(args, **kw):
    p = subprocess.run([str(a) for a in args], capture_output=True, **kw)
    if p.returncode:
        raise AssertionError(f'{args}: exit {p.returncode}\n{p.stdout!r}\n{p.stderr!r}')
    return p.stdout


def mutate_fq(source, old, new):
    """Change exactly one freestanding OM-2 template site, never the hosted runtime."""
    lines = source.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('text fq '):
            parts = json.loads(line[len('text fq '):]).split('~')
            assert parts[0].count(old) == 1, old
            parts[0] = parts[0].replace(old, new)
            lines[i] = 'text fq ' + json.dumps('~'.join(parts))
            return '\n'.join(lines) + '\n'
    raise AssertionError('freestanding OM-2 runtime template missing')


def drop_copyback(source):
    return mutate_fq(source, 'ombr2_copy_bytes(o[i].dst, buf[i], o[i].n);',
                     '(void)ombr2_copy_bytes, (void)buf[i];')


def main():
    with tempfile.TemporaryDirectory(prefix='bridge-freestanding-om2-') as td:
        t = Path(td)
        out = t / 'lib'
        run([ROOT / 'tools/native', '--freestanding', out,
             *UNITS])
        assert not (out / 'libomega_native.so').exists()
        defined = set()
        imports = {}
        for obj in ('omega_native.o', 'omega_api_defs.o'):
            imports[obj] = {line.split()[-1]
                            for line in run(['nm', '-u', out / obj]).decode().splitlines() if line.split()}
            defined |= {line.split()[-1]
                        for line in run(['nm', '--defined-only', '-g', out / obj]).decode().splitlines()
                        if line.split()}
            sections = run(['readelf', '-SW', out / obj]).decode()
            assert '.tbss' not in sections and '.tdata' not in sections
        for obj, names in imports.items():
            assert not names - ALLOWED - defined, (obj, names - ALLOWED - defined)
        linked = t / 'freestanding.o'
        run(['cc', '-r', '-nostdlib', out / 'omega_native.o', out / 'omega_api_defs.o',
             '-o', linked])
        unresolved = {line.split()[-1]
                      for line in run(['nm', '-u', linked]).decode().splitlines() if line.split()}
        assert not unresolved - {'_GLOBAL_OFFSET_TABLE_'}, ('no-libc link imports', unresolved)
        print('PASS OM-2 freestanding no-libc link: native + API objects have no runtime imports')
        assert not (out / 'omega_api.h').exists()
        # The freestanding object compiled as the consumer would, with the required flags.
        run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-Wmissing-prototypes',
             '-ffreestanding', '-fno-builtin', '-fno-stack-protector',
             '-include', out / 'omega_native.h', '-c', out / 'omega_native.c', '-o', t / 'again.o'])
        caller = t / 'fsom2'
        run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', '-I', out,
             ROOT / 'tests/native/v2/fsom2.c', out / 'omega_native.o', out / 'omega_api_defs.o',
             '-o', caller])
        lines = run([caller]).decode().splitlines()
        got = dict(line.split() for line in lines if line.split()[0] in WANT)
        assert got == WANT, got
        assert 'badarg 32 1' in lines and 'outok 0 2 7 1' in lines and 'outtrap 5 1' in lines
        assert 'threads 1' in lines and 'floatbits 1' in lines
        print('PASS OM-2 freestanding: FIPS 180-4 digests, bad-arg and trap leave out untouched, four threads')
        hosted = t / 'hosted'
        run([ROOT / 'tools/native', hosted,
             *UNITS])
        hcaller = t / 'hfsom2'
        run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', '-I', hosted,
             ROOT / 'tests/native/v2/fsom2.c', hosted / 'omega_api_defs.c', '-L', hosted,
             f'-Wl,-rpath,{hosted}', '-lomega_native', '-o', hcaller])
        assert run([hcaller]).decode().splitlines() == lines
        print('PASS OM-2 freestanding outputs exactly match hosted FIPS/out/trap/thread controls')
        # A trap instruction: 133 when the shell reports it, -5 (SIGTRAP) when Python does.
        p = subprocess.run([caller, 'trap'], capture_output=True)
        assert p.returncode in (133, -5) and not p.stdout, (p.returncode, p.stdout)
        print('PASS fapic wrapper traps on a nonzero status (exit 133)')

        # Negative control: drop the copy-back from the runtime. The digest checks must then fail,
        # because the caller's buffer keeps its pre-call fill.
        mutant = t / 'mutant'
        (mutant / 'tools').mkdir(parents=True)
        (mutant / 'src').mkdir()
        shutil.copy2(ROOT / 'tools/native', mutant / 'tools/native')
        (mutant / 'src/native.om').write_text(drop_copyback((ROOT / 'src/native.om').read_text()))
        mout = t / 'mutlib'
        run([mutant / 'tools/native', '--freestanding', mout,
             *UNITS])
        mcaller = t / 'mfsom2'
        run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', '-I', mout,
             ROOT / 'tests/native/v2/fsom2.c', mout / 'omega_native.o', mout / 'omega_api_defs.o',
             '-o', mcaller])
        mp = subprocess.run([mcaller], capture_output=True)
        mlines = mp.stdout.decode().splitlines()
        mgot = dict(line.split() for line in mlines if line.split() and line.split()[0] in WANT)
        # Every digest is the untouched pre-call fill: a crash or partial run is not a detection.
        assert mp.returncode == 0 and mgot == MUTANT, (mp.returncode, mgot)
        print('PASS mutant runtime (copy-back dropped) leaves the pre-call fill in every digest')
        good = (ROOT / 'src/native.om').read_text()
        for name, old, new, witness in (
                ('wrong-zero', 'd[i] = 0;', 'd[i] = 0xa5;', 'outok 0 2 7 0'),
                ('copy-on-trap', 'if (s == OMEGA_OK) {', 'if (1) {', 'outtrap 5 0')):
            tree = t / name
            (tree / 'tools').mkdir(parents=True)
            (tree / 'src').mkdir()
            shutil.copy2(ROOT / 'tools/native', tree / 'tools/native')
            (tree / 'src/native.om').write_text(mutate_fq(good, old, new))
            lib = tree / 'lib'
            run([tree / 'tools/native', '--freestanding', lib, *UNITS])
            exe = tree / 'caller'
            run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
                 '-I', lib, ROOT / 'tests/native/v2/fsom2.c', lib / 'omega_native.o',
                 lib / 'omega_api_defs.o', '-o', exe])
            result = subprocess.run([exe], capture_output=True)
            assert result.returncode == 0 and witness in result.stdout.decode().splitlines(), (
                name, result.returncode, result.stdout, result.stderr)
            print(f'PASS {name} runtime mutant caught by exact witness: {witness}')

        # Force a real undefined libc helper through a volatile function pointer: compilation
        # alone cannot count as detection. The strict import gate must name it and preserve out.
        tree = t / 'libc-import'
        (tree / 'tools').mkdir(parents=True)
        (tree / 'src').mkdir()
        shutil.copy2(ROOT / 'tools/native', tree / 'tools/native')
        imported = ('(void)d;\n'
                    '    void *(*volatile move)(void *, const void *, __SIZE_TYPE__) = __builtin_memmove;\n'
                    '    (void)move(p, s, n);')
        (tree / 'src/native.om').write_text(mutate_fq(
            good, 'for (uint64_t i = 0; i < n; i++) d[i] = s[i];', imported))
        before = (out / 'omega_native.o').read_bytes()
        result = subprocess.run([tree / 'tools/native', '--freestanding', out, *UNITS],
                                capture_output=True)
        assert result.returncode == 1 and b'imports refused by inspection' in result.stderr
        assert b'memmove' in result.stderr and (out / 'omega_native.o').read_bytes() == before
        print('PASS libc-copy import mutant refused by nm gate; installed object unchanged')

        # Generator-only malformed-frame controls reuse real pinned code; none is executed.
        import hashlib
        source = UNITS[2].read_text()
        code = (out / 'work/f64.bin').read_bytes()
        pin = hashlib.sha256(Path(os.environ['OMEGA_NATIVE_OMC2']).read_bytes()).hexdigest()

        def scanner_frame(body, generator=out / 'work/native-gen'):
            frame = body.encode() + b'\0' + f'{len(code):08d}'.encode() + code
            frame += f'omega-unit f64 {pin}\n'.encode()
            return subprocess.run([generator, 'freest'], input=frame, capture_output=True)

        # These are scanner-only frames, never executed with their deliberately reused code.
        # The registry has 1024 DISTINCT names: root + parameter + 1022 assignment names.
        edge = 'om2\nfn edge x ulong to ulong\n'
        edge += ''.join(f'n{i} = 0\n' for i in range(1022))
        edge += 'n0 = 1\nret x\nend\n'  # A duplicate at full capacity must not consume a slot.
        repeated = 'om2\nfn repeat x ulong to ulong\n' + 'x = add x 0\n' * 1025 + 'ret x\nend\n'
        named = source.replace('om2\n', 'om2\nconst CAP ulong 4\n', 1)
        named += ('fn named w view ulong CAP x ulong to ulong\nret x\nend\n'
                  'fn freshnamed w edit uint CAP fresh x ulong to void\n'
                  'put w 0 0\nput w 1 0\nput w 2 0\nput w 3 0\nret\nend\n'
                  'layout box 8\nfield value ulong at 0 little\nend\n'
                  'fn boxed c edit box x ulong to ulong\nret x\nend\n')
        results = [(label, scanner_frame(body)) for label, body in
                   (('duplicate-at-capacity', edge), ('repeated-name', repeated),
                    ('named-extents', named))]
        for label, result in results:
            assert result.returncode == 0 and result.stdout, (
                label, result.returncode, result.stdout, result.stderr)
        too_many = edge.replace('ret x\n', 'overflow = 0\nret x\n')
        result = scanner_frame(too_many)
        assert result.returncode == 110 and not result.stdout, (
            'distinct-name-overflow', result.returncode, result.stdout, result.stderr)
        print('PASS distinct-name boundary, duplicate at full capacity, repeated assignments and named/fresh extents')
        dedup = ('for j ulong n\nif eq fmatch k get fns j get fne j 1\n'
                 'ret\nend\nend\n')
        assert good.count(dedup) == 1
        generator = t / 'dedup-mutant-gen'
        generator.write_bytes(run([os.environ['OMEGA_NATIVE_OMC']],
                                  input=good.replace(dedup, '').encode()))
        generator.chmod(0o755)
        result = scanner_frame(repeated, generator)
        assert result.returncode == 110 and not result.stdout, (
            'name-dedup-mutant', result.returncode, result.stdout, result.stderr)
        print('PASS name-dedup mutant restores repeated-name refusal and is caught')
        refusals = {
            'public-f64': source.replace('mode ulong', 'mode f64'),
            'private-f128-type': source.replace('fn average a f64', 'fn average a f128'),
            'malformed-f32-literal': source.replace('2.0e+0', '2.0e+f32'),
            'private-f128-after-fresh': source + (
                'fn hidden w edit uint 4 fresh x f128 to void\n'
                'put w 0 0\nput w 1 0\nput w 2 0\nput w 3 0\nret\nend\n'),
            'private-f128-after-named-extent': source.replace(
                'om2\n', 'om2\nconst CAP ulong 4\n', 1) + (
                    'fn hidden w view ulong CAP x f128 to void\nret\nend\n'),
            'malformed-f64-literal': source.replace('2.0e+0', '2.0e+'),
            'unused-host-helper': source + 'fn hidden to ulong\nret monons\nend\n',
            'global': source.replace('om2\n', 'om2\nglobal storage ulong 1\n', 1),
        }
        for name, refused in refusals.items():
            assert refused != source
            frame = refused.encode() + b'\0' + f'{len(code):08d}'.encode() + code
            frame += f'omega-unit f64 {pin}\n'.encode()
            result = subprocess.run([out / 'work/native-gen', 'freest'],
                                    input=frame, capture_output=True)
            assert result.returncode == 110 and not result.stdout, (
                name, result.returncode, result.stdout, result.stderr)
        print('PASS OM-2 public floats, unsupported private type, malformed literals, unused host helper and storage refused before output')
        print(run([sys.executable, ROOT / 'tests/native/test_freestanding_f32.py',
                   '--out', t / 'f32']).decode(), end='')


if __name__ == '__main__':
    main()
