#pragma once
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include "jd_codec.h"
namespace jd_global {
inline int records=0,next_round=0;
inline void record(int logical,int body,int reference,int crew,int n,const std::uint16_t* groups,const bool* valid,const std::int16_t* x,std::uint64_t f0,std::uint64_t f1){
    char row[16384];int k=std::snprintf(row,sizeof row,"JGT1 %d %u %d %d %d %d %d %llu %llu ",logical,bc::round_number(),body,records,reference,crew,n,static_cast<unsigned long long>(f0),static_cast<unsigned long long>(f1));
    k+=jd_codec::hex_simd(reinterpret_cast<const std::uint8_t*>(groups),2*n,row+k,sizeof row-k);row[k++]=' ';
    for(int j=0;j<n;++j)row[k++]=valid[j]?'1':'0';row[k++]=' ';
    k+=jd_codec::hex_simd(reinterpret_cast<const std::uint8_t*>(x),2*n*48,row+k,sizeof row-k);row[k++]='\n';
    std::fwrite(row,1,k,stdout);
    std::printf("JGE1 %d %d %u %llu\n",body,records,bc::round_number(),static_cast<unsigned long long>(bc::fuel_remaining()));std::fflush(stdout);
}
}
