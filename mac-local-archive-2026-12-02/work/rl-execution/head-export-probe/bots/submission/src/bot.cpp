#include <cambc.h>
#include <cstdio>
#include "fixtures.h"
#include "optimized_head.h"
int main(){for(int b=0;b<32;++b){double p[7],a; jd_head::probabilities(weights,contexts+b*160,camps+b*160,features+b*40,native+b*11,10,valid+b*11,mapping+b*11,references[b],7,p,a);std::printf("EXPORT %d %.17g",b,a);for(double v:p)std::printf(" %.17g",v);std::printf("\n");}std::fflush(stdout);cambc::resign();cambc::end_turn();}
