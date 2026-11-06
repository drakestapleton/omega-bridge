#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Compare historical generated C, admitting only counted span zero-init insertions."""
from pathlib import Path
import sys

OLD = b'ombr_span sp[7];'
NEW = b'ombr_span sp[7] = {{0}};'

def compare(old, new, expected):
    if old.count(OLD) != expected or new.count(NEW) != expected:
        raise ValueError('span declaration count differs from the explicit fixture count')
    i = j = count = 0
    while i < len(old) and j < len(new):
        if old.startswith(OLD, i) and new.startswith(NEW, j):
            i += len(OLD)
            j += len(NEW)
            count += 1
        elif old[i] == new[j]:
            i += 1
            j += 1
        else:
            raise ValueError(f'non-span byte difference at historical/current offsets {i}/{j}')
    if i != len(old) or j != len(new) or count != expected:
        raise ValueError('length or replacement count differs')
    return count

def self_test():
    old = b'void wrapper(void) { ' + OLD + b' unsigned ns = 0; }\n'
    new = old.replace(OLD, NEW)
    assert compare(old, new, 1) == 1
    assert compare(old + old, new + new, 2) == 2
    controls = [
        (old, new.replace(b'ns = 0', b'ns = 1'), 1),  # One other byte in the same wrapper.
        (old, old, 1),                              # Missing normalization.
        (old + old, new + new, 1),                 # Stray normalization.
        (old, new.replace(b' = {{0}};', b'={{0}};'), 1),
        (old.replace(b'[7]', b'[8]'), new.replace(b'[7]', b'[8]'), 1),
    ]
    for before, after, count in controls:
        try:
            compare(before, after, count)
        except ValueError:
            continue
        raise AssertionError('historical span comparison accepted a forbidden change')
    print('SPAN-COMPARE PASS (counts 1/2; five refusal controls, including other-byte mutation)')

if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        self_test()
    else:
        try:
            count = compare(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes(), int(sys.argv[3]))
        except ValueError as e:
            print(f'SPAN-COMPARE FAIL {e}', file=sys.stderr)
            sys.exit(1)
        print(f'SPAN-COMPARE PASS normalized={count}')
