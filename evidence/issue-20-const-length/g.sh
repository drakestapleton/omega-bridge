export OMEGA_NATIVE_OMC=/tmp/sweep/L7/omc-734f OMEGA_NATIVE_X86_OMC=/tmp/sweep/L7/omc-be8c CC=x86_64-linux-gnu-gcc
for w in ob w23; do for u in cnst lit unk; do
 rm -rf out-$w-$u; /tmp/sweep/Dra103Bridge/$w/tools/native --target x86linux out-$w-$u $u.om > $w-$u.log 2>&1; echo "$w x86 $u rc=$? $(tail -1 $w-$u.log)"
done
 rm -rf a-$w; OMEGA_NATIVE_X86_OMC= CC=cc /tmp/sweep/Dra103Bridge/$w/tools/native a-$w cnst.om > a-$w.log 2>&1; echo "$w aarch64 cnst rc=$? $(tail -1 a-$w.log)"
done
