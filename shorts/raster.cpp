#include <cmath>
#include <algorithm>
#include <cstdint>
extern "C" void raster_keep(int W,int H,int N,const float* T,const uint8_t* C,uint8_t* pix,float* depth){
 for(int n=0;n<N;n++){
  const float *p=T+9*n; float x0=p[0],y0=p[1],z0=p[2],x1=p[3],y1=p[4],z1=p[5],x2=p[6],y2=p[7],z2=p[8];
  float a=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2);if(std::abs(a)<1e-7) continue;
  int l=std::max(0,(int)std::floor(std::min({x0,x1,x2}))),r=std::min(W-1,(int)std::ceil(std::max({x0,x1,x2})));
  int t=std::max(0,(int)std::floor(std::min({y0,y1,y2}))),b=std::min(H-1,(int)std::ceil(std::max({y0,y1,y2})));
  float inv=1.f/a, ax=(y1-y2)*inv,ay=(x2-x1)*inv,bx=(y2-y0)*inv,by=(x0-x2)*inv;
  const uint8_t* c=C+3*n;
  for(int yy=t;yy<=b;yy++){float u=ax*(l+.5f-x2)+ay*(yy+.5f-y2),v=bx*(l+.5f-x2)+by*(yy+.5f-y2);
   for(int xx=l;xx<=r;xx++,u+=ax,v+=bx){float w=1-u-v;if(u>=-.0001f&&v>=-.0001f&&w>=-.0001f){float z=u*z0+v*z1+w*z2;int i=yy*W+xx;if(z<depth[i]){depth[i]=z;pix[3*i]=c[0];pix[3*i+1]=c[1];pix[3*i+2]=c[2];}}}
  }
 }
}

extern "C" void raster(int W,int H,int N,const float* T,const uint8_t* C,uint8_t* pix,float* depth){std::fill(depth,depth+W*H,1e9f);raster_keep(W,H,N,T,C,pix,depth);}
