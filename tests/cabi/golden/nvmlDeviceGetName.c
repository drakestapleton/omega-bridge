__attribute__((visibility("default"))) nvmlReturn_t nvmlDeviceGetName(nvmlDevice_t device, char *name, unsigned int length){
  uint64_t o_f[6]={999},o_d=1;int o_ok=0;
  if(pthread_mutex_lock(&FxLock))return (nvmlReturn_t)999;
  o_f[2]=o_hi11(device);
  o_f[3]=name!=NULL;
  o_f[5]=(uint64_t)(uint32_t)length;
  if(!omega_fx_name(&o_d,o_f,6,FxState,8,FxBytes,512)&&!o_d&&o_in2(o_f[0])&&!(o_f[1]&~UINT64_C(1))){
    o_ok=1;
    if(o_f[1]&UINT64_C(1)&&(!name||o_f[4]>(uint64_t)length||o_f[4]>512||!o_f[4]||FxBytes[0+o_f[4]-1]))o_ok=0;
  }
  if(o_ok){
    if(o_f[1]&UINT64_C(1))memcpy(name,FxBytes+0,o_f[4]);
  }
  pthread_mutex_unlock(&FxLock);
  return o_ok?(nvmlReturn_t)o_f[0]:(nvmlReturn_t)999;
}
