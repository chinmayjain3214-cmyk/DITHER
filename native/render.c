#include "match.cl"
#define API __declspec(dllexport)
API void match_cells(int start,int end,const uchar *rgba,const uchar *lum,const uchar *mask,
    const float *glyphs,const uchar *prev,const float *params,uchar *output) {
    for(int i=start;i<end;i++) cell(i,rgba,lum,mask,glyphs,prev,params,output);
}

// Paint directly into the destination. Clip the edge cells to the content box.
API void paint(int first,int last,int width,int cols,int cw,int ch,int left,int top,
    int right,int bottom,int transparent,const uchar *cells,const uchar *atlas,uchar *dst) {
    for(int y=first;y<last;y++){
        const uchar *row=cells+(size_t)(y/ch)*cols*12;
        for(int x=left;x<right;){
            int k=x/cw, dx=x%cw, len=cw-dx;
            if(len>right-x) len=right-x;
            const uchar *c=row+k*12;
            const uchar *ink=atlas+((size_t)(c[0]+256*c[1])*ch+y%ch)*cw+dx;
            uchar *pixel=dst+((size_t)y*width+x)*4;
            for(int j=0;j<len;j++,pixel+=4){
                int f=ink[j];
                if(transparent){
                    pixel[0]=c[2];pixel[1]=c[3];pixel[2]=c[4];
                    pixel[3]=(f*c[8]+127)/255;
                }else{
                    for(int z=0;z<3;z++)
                        pixel[z]=((f*c[2+z]+(255-f)*c[5+z])*c[8]+32512)/65025;
                    pixel[3]=255;
                }
            }
            x+=len;
        }
    }
}
