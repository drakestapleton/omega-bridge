Q=~/work/bridge-x86/build/qemu-oracle/build/qemu-x86_64
for d in out-w23-cnst out-w23-lit; do x86_64-linux-gnu-gcc -I$d call.c -L$d -lomega_native -Wl,-rpath,'$ORIGIN' -o $d/call && $Q -L /usr/x86_64-linux-gnu $d/call; echo "$d rc=$?"; done
