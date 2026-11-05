cd /tmp/sweep/Dra103Bridge/i20
echo "# omega-bridge#20: integer const as an array length. $(date -u +%FT%TZ)"
echo "# compilers (sha256 prefix = file name): omc-734f bridge OM-1 pin; omc-b4f4 omega-mv main; omc-be8c bridge x86 pin; omc-2c82 omega_torch kernels"
echo "## 1. direct compile (stdin -> code); cnst.om vs lit.om"
sh c.sh
echo "## 2. tools/native: ob = main 7af4d11 (red), w23 = feat/omega-torch-m1 (green)"
sh g.sh
echo "## 3. generated bindings, cnst vs lit (w23, x86linux): only the signature comment differs"
for f in omega_native.c omega_native.h omega_native.py omega_native.rs omega_native.zig omega_native.go; do cmp -s out-w23-cnst/$f out-w23-lit/$f && echo "$f identical" || { echo "$f:"; diff out-w23-cnst/$f out-w23-lit/$f; }; done
echo "## 4. C caller under QEMU 10.0.14 (EMULATED; physical x86 NOT_RUN)"
sh q.sh
