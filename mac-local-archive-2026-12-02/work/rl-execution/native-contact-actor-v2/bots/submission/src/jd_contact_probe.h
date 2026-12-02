#pragma once
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include "jd_codec.h"
namespace jd_contact {
inline int calls=0, hooks=0, opportunities=0, low_fuel=0, records=0;
// Initial trainable head: all zero; keep receives a fixed +2 logit prior.
inline constexpr std::array<std::int16_t,48*8> W{-512,-415,-318,0,0,0,0,0,-441,-344,-247,0,0,0,0,0,-370,-273,-176,0,0,0,0,0,-299,-202,-105,0,0,0,0,0,-228,-131,-34,0,0,0,0,0,-157,-60,37,0,0,0,0,0,-86,11,108,0,0,0,0,0,-15,82,179,0,0,0,0,0,56,153,250,0,0,0,0,0,127,224,321,0,0,0,0,0,198,295,392,0,0,0,0,0,269,366,463,0,0,0,0,0,340,437,-491,0,0,0,0,0,411,508,-420,0,0,0,0,0,482,-446,-349,0,0,0,0,0,-472,-375,-278,0,0,0,0,0,-401,-304,-207,0,0,0,0,0,-330,-233,-136,0,0,0,0,0,-259,-162,-65,0,0,0,0,0,-188,-91,6,0,0,0,0,0,-117,-20,77,0,0,0,0,0,-46,51,148,0,0,0,0,0,25,122,219,0,0,0,0,0,96,193,290,0,0,0,0,0,167,264,361,0,0,0,0,0,238,335,432,0,0,0,0,0,309,406,503,0,0,0,0,0,380,477,-451,0,0,0,0,0,451,-477,-380,0,0,0,0,0,-503,-406,-309,0,0,0,0,0,-432,-335,-238,0,0,0,0,0,-361,-264,-167,0,0,0,0,0,-290,-193,-96,0,0,0,0,0,-219,-122,-25,0,0,0,0,0,-148,-51,46,0,0,0,0,0,-77,20,117,0,0,0,0,0,-6,91,188,0,0,0,0,0,65,162,259,0,0,0,0,0,136,233,330,0,0,0,0,0,207,304,401,0,0,0,0,0,278,375,472,0,0,0,0,0,349,446,-482,0,0,0,0,0,420,-508,-411,0,0,0,0,0,491,-437,-340,0,0,0,0,0,-463,-366,-269,0,0,0,0,0,-392,-295,-198,0,0,0,0,0,-321,-224,-127,0,0,0,0,0,-250,-153,-56,0,0,0,0,0};
inline constexpr std::int16_t bias[8]={13,-9,7,0,0,0,0,0};
#ifndef JD_CONTACT_SEED
#define JD_CONTACT_SEED 110701ULL
#endif
inline std::uint64_t rng=JD_CONTACT_SEED;
inline bool rng_initialized=false;
inline void initialize_rng(int body){
    if(!rng_initialized){rng^=static_cast<std::uint64_t>(body)*0xd1342543de82ef95ULL;rng_initialized=true;}
}
inline double uniform(){
    rng+=0x9e3779b97f4a7c15ULL;auto z=rng;
    z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;
    z^=z>>31;
    return static_cast<double>(z>>11)*0x1.0p-53;
}
inline int choose(const bool* valid,const std::int16_t* z,double* prob){
    double logits[3], maximum=-1e100,total=0;
    for(int j=0;j<3;++j){logits[j]=z[j]/1024.0+(j==0?2.0:0.0);if(valid[j])maximum=std::max(maximum,logits[j]);}
    for(int j=0;j<3;++j){prob[j]=valid[j]?std::exp(logits[j]-maximum):0;total+=prob[j];}
    for(int j=0;j<3;++j)prob[j]/=total;
    const double u=uniform();double c=0;int last=0;
    for(int j=0;j<3;++j)if(valid[j]){last=j;c+=prob[j];if(u<c)return j;}
    return last;
}
inline void score(const std::int16_t* x,std::int16_t* z){
    auto acc=wasm_v128_load(bias);
    for(int i=0;i<48;++i)if(x[i])acc=wasm_i16x8_add_sat(acc,wasm_i16x8_q15mulr_sat(wasm_v128_load(W.data()+8*i),wasm_i16x8_splat(x[i])));
    wasm_v128_store(z,acc);
}
inline void record(int logical,int body,int seq,int ref_win,int ref_danger,const bool* valid,const std::int16_t* x,const std::int16_t* z,int action,const double* prob){
    char row[1024];int n=std::snprintf(row,sizeof row,"JCA1 %d %u %d %d %d %d %d %.17g %.17g %.17g ",logical,bc::round_number(),body,seq,ref_win,ref_danger,action,prob[0],prob[1],prob[2]);
    for(int j=0;j<3;++j)row[n++]=valid[j]?'1':'0';row[n++]=' ';
    n+=jd_codec::hex_simd(reinterpret_cast<const std::uint8_t*>(x),96,row+n,sizeof row-n);row[n++]=' ';
    n+=jd_codec::hex_simd(reinterpret_cast<const std::uint8_t*>(z),16,row+n,sizeof row-n);row[n++]='\n';
    std::fwrite(row,1,n,stdout);std::fflush(stdout);
}
}
