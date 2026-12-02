#include "clrl_actor.h"
extern "C" void jd_forward(const short* x,const float* h,int reset,float* logits,float* hn,unsigned* mask) { clrl_actor::Out o;clrl_actor::forward(x,h,reset!=0,o);*mask=0;for(int i=0;i<13;++i){logits[i]=o.logits[i];if(o.legal[i])*mask|=1u<<i;}for(int i=0;i<clrl_actor::kH;++i)hn[i]=o.h[i];}
