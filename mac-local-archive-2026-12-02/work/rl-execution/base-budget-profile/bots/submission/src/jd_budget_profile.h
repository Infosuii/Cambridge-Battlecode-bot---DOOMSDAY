#pragma once
#include <cstdint>
#include <cstdio>
namespace jdbp {
enum Section { turn, heuristic_score, neural_lazy, neural_decide, neural_background, farm, count };
inline std::uint64_t used[count] = {}, calls[count] = {}, interrupted[count] = {}, maxima[count] = {};
struct Scope {
 int id; std::uint64_t f; std::uint32_t r;
 explicit Scope(int i):id(i),f(bc::fuel_remaining()),r(bc::round_number()) {}
 ~Scope(){const auto now=bc::fuel_remaining();++calls[id];
  if (bc::round_number()!=r || now>f) {++interrupted[id];return;}
  const auto n=f-now;used[id]+=n;if(n>maxima[id])maxima[id]=n;
 }
};
inline void report(){
 static std::uint32_t last=0; const auto r=bc::round_number();
 if (r<last+250 || bc::fuel_remaining()<10000u) return;
 last=r;
 for(int i=0;i<count;++i) std::printf("JDBP %u %u %d %llu %llu %llu %llu\n",r,static_cast<unsigned>(static_cast<bc::handle_champion_t>(bc::self())),i,
  static_cast<unsigned long long>(calls[i]),static_cast<unsigned long long>(used[i]),
  static_cast<unsigned long long>(interrupted[i]),static_cast<unsigned long long>(maxima[i]));
}
}
