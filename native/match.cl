// Shared C/OpenCL kernel. 4x4 luminance and RGB patches, 24 floats per glyph.
// Each work item owns one 12-byte cell. All colours are in display RGB.
#ifdef __OPENCL_VERSION__
#define GLOBAL __global
#define root sqrt
#define ab fabs
#else
#include <math.h>
typedef unsigned char uchar;
#define GLOBAL
#define root sqrtf
#define ab fabsf
#endif
static inline float sat(float v) { return v<0?0:(v>1?1:v); }
static inline uchar bytef(float v) { return (uchar)(255.0f*sat(v/255.0f)+0.5f); }

static inline void cell(int id, GLOBAL const uchar *rgb, GLOBAL const uchar *lum,
    GLOBAL const uchar *mask, GLOBAL const float *atlas, GLOBAL const uchar *history,
    GLOBAL const float *p, GLOBAL uchar *out) {
    int cols=(int)p[0], count=(int)p[1], quality=(int)p[2];
    int off=(id/cols)*cols*16+(id%cols)*4;
    out+=id*12;
    history+=id*12;
    float subject=mask[id]/255.0f, emphasis=p[3]*subject;
    float sm=p[4]*(1-subject), avg=0, a=0, samples[16], col[3]={0},diff[3]={0};
    for(int i=0;i<16;i++){
        int j=off+(i/4)*(cols*4)+i%4;
        float l=lum[j];
        samples[i]=l; avg+=l;
        for(int c=0;c<3;c++) col[c]+=rgb[4*j+c];
        a+=rgb[4*j+3];
    }
    avg*=0.0625f;
    float power=0,h=0,v=0,diag=0;
    for(int i=0;i<16;i++){
        float d=samples[i]-avg;
        power+=d*d;
        h+=d*(i%4-1.5f); v+=d*(i/4-1.5f);
        diag+=d*(i%4-1.5f)*(i/4-1.5f);
        int j=off+(i/4)*cols*4+i%4;
        for(int c=0;c<3;c++) diff[c]+=(rgb[4*j+c]-col[c]/16)*d;
    }
    float std=root(power/16+1), inv=1.0f/(std*16);
    float edge=sat((std-2)/42)*(1-sm);
    float detail=p[5]*(0.72f+0.65f*emphasis);
    float shape=edge*(0.08f+0.42f*p[6]+detail*0.17f);
    float tone=sat(avg/255);
    float target=sat((p[7]==2||p[7]==3?0.0f:0.20f)+tone*(p[7]==2||p[7]==3?1.0f:0.78f)
                     +edge*0.07f);
    float delta=ab(avg-history[9])+ab(std-history[11])*0.7f;
    float hold=p[8]*sat(1-delta/18);
    int previous=history[0]+256*history[1], win=0;
    if(p[9]>0){
        const int bits[8]={1,8,2,16,4,32,64,128};
        const int order[8]={0,5,6,3,2,7,4,1};
        for(int i=0;i<8;i++){
            float l=(samples[2*i]+samples[2*i+1])*0.5f;
            float score=target+(l-avg)*(0.004f+detail*0.01f)*(1-sm);
            if(score+hold*((previous&bits[i])?0.08f:-0.08f)>(order[i]+0.45f)/8)
                win|=bits[i];
        }
    } else {
        int lo=0,hi=count;
        if(quality!=2){
            int left=0,right=count;
            while(left<right){
                int mid=(left+right)/2;
                if(atlas[24*mid+16]<target) left=mid+1; else right=mid;
            }
            int radius=quality?12+(int)(edge*20):4+(int)(edge*4);
            lo=left>radius?left-radius:0; hi=left+radius<count?left+radius:count;
        }
        float best=1e9f;
        for(int n=lo;n<hi;n++){
            GLOBAL const float *g=atlas+24*n;
            float dist=g[16]-target;
            float cost=dist*dist*2.6f;
            if(shape>0.002f){
                float response=0;
                for(int k=0;k<16;k++) response+=(samples[k]-avg)*g[k];
                float moment=(h*g[17]+v*g[18]+diag*g[19])*inv;
                cost-=shape*((response*inv)*0.78f+moment*0.18f+g[20]*detail*0.04f);
            }
            if(n==previous) cost-=hold*0.034f;
            if(cost<best){best=cost;win=n;}
        }
    }
    out[0]=(uchar)win; out[1]=(uchar)(win>>8);
    float coverage=atlas[win*24+21];
    float gain=1+(0.60f-coverage)*0.96f;
    float peak=1, fg[3], bg[3];
    for(int c=0;c<3;c++){
        float mean=col[c]/16;
        float d=diff[c]*inv*(1-sm);
        float ink=mean+d*(0.48f+emphasis*0.28f);
        fg[c]=p[7]==1?avg:p[7]==2?255:p[7]==3?p[12+c]:ink;
        if(fg[c]>peak) peak=fg[c];
        bg[c]=p[10]==1?mean*0.38f:p[10]==2?(mean-0.55f*d):p[10]==3?p[15+c]:0;
    }
    if(gain*peak>255) gain=255/peak;
    if(p[7]>=2)gain=1;
    for(int c=0;c<3;c++){
        float value=fg[c]*gain;
        float w=hold*sat(1-ab(value-history[2+c])/32);
        out[c+2]=bytef(value+(history[2+c]-value)*w);
        out[c+5]=bytef(bg[c]*p[11]);
    }
    out[8]=bytef(a/16*(p[18]>0?subject:1));
    out[9]=bytef(avg);out[10]=mask[id];out[11]=bytef(std);
}
#ifdef __OPENCL_VERSION__
__kernel void match(__global const uchar *rgb,__global const uchar *lum,
  __global const uchar *mask,__global const float *atlas,__global const uchar *prev,
  __global const float *p,__global uchar *out) {
    cell(get_global_id(0),rgb,lum,mask,atlas,prev,p,out);
}
#endif
