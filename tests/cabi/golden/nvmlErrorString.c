__attribute__((visibility("default"))) const char *nvmlErrorString(nvmlReturn_t result){
  uint64_t o_f[3]={4},o_d=1;const char *o_r=o_fb27;
  if(pthread_mutex_lock(&FxLock))return o_fb27;
  o_f[2]=(uint64_t)(int64_t)(int32_t)result;
  if(!omega_fx_err(&o_d,o_f,3,FxTexts,128,FxState,8)&&!o_d&&o_f[0]<4&&o_f[1]<32&&!FxTexts[o_f[0]*32+o_f[1]])o_r=(const char*)FxTexts+o_f[0]*32;
  pthread_mutex_unlock(&FxLock);
  return o_r;
}
