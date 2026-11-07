__attribute__((visibility("default"))) nvmlReturn_t nvmlDeviceGetCount_v2(unsigned int *deviceCount){
  uint64_t o_f[4]={999},o_d=1;int o_ok=0;
  if(pthread_mutex_lock(&FxLock))return (nvmlReturn_t)999;
  o_f[2]=deviceCount!=NULL;
  if(!omega_fx_count(&o_d,o_f,4,FxState,8)&&!o_d&&o_in2(o_f[0])&&!(o_f[1]&~UINT64_C(1))){
    o_ok=1;
    if(o_f[1]&UINT64_C(1)&&(!deviceCount||o_f[3]>UINT32_MAX))o_ok=0;
  }
  if(o_ok){
    if(o_f[1]&UINT64_C(1))*deviceCount=(unsigned int)o_f[3];
  }
  pthread_mutex_unlock(&FxLock);
  return o_ok?(nvmlReturn_t)o_f[0]:(nvmlReturn_t)999;
}
