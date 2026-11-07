#!/bin/sh
# Scratch runner (not shipped): fresh-clone verification of omega-bridge#83 at $1.
set -u
H=$1
R=/tmp/bab/fc
E=$R/ev-bridge
rm -rf $R/bridge $R/negb-* $R/cud $E
mkdir -p $E
export OMEGA_SEED=$HOME/work/finish/nvml365-bridge/build/bootstrap/omc
export OMEGA_SEEDED_OMC=$HOME/work/finish/nvml365-tools/omc
git clone -q ~/work/bridgeabi $R/bridge && git -C $R/bridge checkout -q "$H" || exit 9
git clone -q ~/work/finish/CUDApp-365 $R/cud && git -C $R/cud checkout -q dbb1b5002fd7d96ff4695b2da4dcb3238db226c2 || exit 9
export FREEST_CUDAPP_ROOT=$R/cud
cd $R/bridge
{ echo "tested trees (git rev-parse HEAD:<path>; the citable commit carries these same objects):"; for p in src tools tests docs .github README.md; do echo "  $p $(git rev-parse HEAD:$p)"; done; echo "src/toc.om sha256: $(sha256sum < src/toc.om | cut -c1-64)"; echo "tools/bridge-seeded sha256: $(sha256sum < tools/bridge-seeded | cut -c1-64)"; echo "base: d8174ed"; echo "OMEGA_SEED sha256: $(sha256sum < $OMEGA_SEED)"; echo "OMEGA_SEEDED_OMC sha256: $(sha256sum < $OMEGA_SEEDED_OMC)"; echo "cc (ORACLE): $(cc --version | sed -n 1p)"; echo "nm (ORACLE): $(nm --version | sed -n 1p)"; echo "python3 (harness): $(python3 --version)"; } > $E/env.txt
run() { name=$1; shift; "$@" > $E/$name.log 2>&1; echo "rc=$?" >> $E/$name.log; echo "$name $(tail -1 $E/$name.log)"; }
run build sh tools/build.sh
run test-sh sh tools/test.sh
run seeded python3 tests/seeded.py
run seeded_float python3 tests/seeded_float.py
run seeded_views python3 tests/seeded_views.py
run seeded_runtime_views python3 tests/seeded_runtime_views.py
run freest python3 tests/freest.py
run freest_views python3 tests/freest_views.py
cat tests/cabi/proc.om tests/cabi/gate.om | "$OMEGA_SEEDED_OMC" > build/cabi-gate && chmod +x build/cabi-gate
run cabi-gate build/cabi-gate
run cabi-gate-unconfigured env -u OMEGA_SEEDED_OMC build/cabi-gate
# Negative control 1: one golden byte changed must fail the gate.
cp -a $R/bridge $R/negb-golden
cd $R/negb-golden && sed -i '0,/o_ok=1;/s//o_ok=1; /' tests/cabi/golden/nvmlDeviceGetName.c
run neg-golden-byte build/cabi-gate
# Negative control 2: an emitter that skips the provenance digest check must fail the gate.
cp -a $R/bridge $R/negb-noprov
cd $R/negb-noprov && sed -i '/^fn ab_lib_main/,/^ab_scan$/{/^ab_provsum$/d}' src/toc.om && ! git diff --quiet -- src/toc.om && git diff -- src/toc.om > $E/neg-no-provsum.diff && sh tools/build.sh > /dev/null 2>&1 || { echo "neg-no-provsum: mutation not applied" > $E/neg-no-provsum.log; exit 8; }
run neg-no-provsum build/cabi-gate
# Negative control 3: the base d8174ed emitter with this gate must fail.
cp -a $R/bridge $R/negb-base
cd $R/negb-base && git checkout -q d8174ed -- src/toc.om tools/bridge-seeded && sh tools/build.sh > /dev/null 2>&1
run neg-base-d8174ed build/cabi-gate
