#include <stdio.h>
#include <stdint.h>
#include "omega_native.h"
int main(void){uint64_t b[4]={1,2,3,4},r=0;uint32_t s=omega_f(&r,b,4,10);
int ok=s==0&&r==14&&b[0]==11&&b[3]==14;uint64_t r2=0;uint32_t s2=omega_f(&r2,b,3,10);
ok=ok&&s2!=0;printf("%s status=%u result=%lu buf0=%lu wronglen_status=%u\n",ok?"PASS":"FAIL",s,(unsigned long)r,(unsigned long)b[0],s2);return !ok;}
