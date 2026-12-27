// Local DirectShow graph test. Loads the unregistered filter by absolute path,
// receives frames through the Windows sample grabber and checks their colours.
#define COBJMACROS
#include <windows.h>
#include <dshow.h>
#include <stdio.h>
// Isolated channel 74 ('z') uses the service base byte plus 1 + 74.
static GUID source={0x5c2cd55c,0x92ad,0x4999,{0x86,0x66,0x91,0x2b,0xd3,0xe7,0,0x5b}};
static GUID grabber={0xc1f400a0,0x3f08,0x11d3,{0x9f,0x0b,0,0x60,0x08,0x03,0x9e,0x37}};
static GUID null_sink={0xc1f400a4,0x3f08,0x11d3,{0x9f,0x0b,0,0x60,0x08,0x03,0x9e,0x37}};
static GUID sample_interface={0x6b652fff,0x11fe,0x4fce,{0x92,0xad,0x02,0x66,0xb5,0xd7,0xc7,0x8f}};
typedef struct Grab Grab;
typedef struct Vtable {
    void *base[4];
    HRESULT (WINAPI *format)(Grab*,AM_MEDIA_TYPE*);
    HRESULT (WINAPI *connected)(Grab*,AM_MEDIA_TYPE*);
    HRESULT (WINAPI *buffer)(Grab*,BOOL);
    HRESULT (WINAPI *read)(Grab*,long*,long*);
} Vtable;
struct Grab { Vtable *v; };
#define CHECK(expr) do {HRESULT r=(expr); if(FAILED(r)){fprintf(stderr,"line %d: %08lx\n",__LINE__,r);return 2;}}while(0)
typedef HRESULT (WINAPI *Factory)(REFCLSID,REFIID,LPVOID*);
// Sample a patch in display coordinates, honoring the negotiated DIB direction.
static char patch(const unsigned char *data, const BITMAPINFOHEADER *fmt, int x, int y) {
    int h=abs(fmt->biHeight), px=fmt->biBitCount/8;
    int pitch=(fmt->biWidth*px+3)&~3;
    int r=0,g=0,b=0;
    for(int dy=-8;dy<8;dy++){
        int row=fmt->biHeight>0 ? h-1-(y+dy) : y+dy;
        for(int dx=-8;dx<8;dx++){
            const unsigned char *pixel=data+row*pitch+(x+dx)*px;
            b+=pixel[0]; g+=pixel[1]; r+=pixel[2];
        }
    }
    if(r>180*256&&g>180*256&&b<50*256)return 'Y';
    if(r>180*256&&g<50*256&&b<50*256)return 'R';
    if(g>180*256&&r<50*256&&b<50*256)return 'G';
    if(b>180*256&&r<50*256&&g<50*256)return 'B';
    return '?';
}

int main(int argc,char **argv) {
    if(argc!=2)return 1;
    CHECK(CoInitializeEx(NULL,COINIT_MULTITHREADED));
    HMODULE mod=LoadLibraryExA(argv[1],NULL,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!mod){fprintf(stderr,"Load error %ld\n",GetLastError()); return 2;}
    Factory factory=(Factory)GetProcAddress(mod,"DllGetClassObject");
    if(!factory)return 2;
    IClassFactory *f;
    CHECK(factory(&source,&IID_IClassFactory,(void**)&f));
    IBaseFilter *cam,*sink,*grab;
    IGraphBuilder *graph;
    ICaptureGraphBuilder2 *builder;
    IMediaControl *control;
    Grab *g;
    CHECK(IClassFactory_CreateInstance(f,NULL,&IID_IBaseFilter,(void**)&cam));
    CHECK(CoCreateInstance(&CLSID_FilterGraph,NULL,CLSCTX_INPROC_SERVER,&IID_IGraphBuilder,(void**)&graph));
    CHECK(CoCreateInstance(&CLSID_CaptureGraphBuilder2,NULL,CLSCTX_INPROC_SERVER,&IID_ICaptureGraphBuilder2,(void**)&builder));
    CHECK(ICaptureGraphBuilder2_SetFiltergraph(builder,graph));
    CHECK(CoCreateInstance(&grabber,NULL,CLSCTX_INPROC_SERVER,&IID_IBaseFilter,(void**)&grab));
    CHECK(CoCreateInstance(&null_sink,NULL,CLSCTX_INPROC_SERVER,&IID_IBaseFilter,(void**)&sink));
    CHECK(IBaseFilter_QueryInterface(grab,&sample_interface,(void**)&g));
    CHECK(g->v->buffer(g,TRUE));
    CHECK(IGraphBuilder_AddFilter(graph,cam,L"DITHER Camera"));
    CHECK(IGraphBuilder_AddFilter(graph,grab,L"Sampler"));
    CHECK(IGraphBuilder_AddFilter(graph,sink,L"Null"));
    CHECK(ICaptureGraphBuilder2_RenderStream(builder,&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,(IUnknown*)cam,grab,sink));
    CHECK(IGraphBuilder_QueryInterface(graph,&IID_IMediaControl,(void**)&control));
    AM_MEDIA_TYPE mt={0};
    CHECK(g->v->connected(g,&mt));
    if(!IsEqualGUID(&mt.formattype,&FORMAT_VideoInfo)||mt.cbFormat<sizeof(VIDEOINFOHEADER))return 4;
    BITMAPINFOHEADER fmt=((VIDEOINFOHEADER*)mt.pbFormat)->bmiHeader;
    CoTaskMemFree(mt.pbFormat);
    if(mt.pUnk)IUnknown_Release(mt.pUnk);
    int w=fmt.biWidth,h=abs(fmt.biHeight),bits=fmt.biBitCount;
    if(w<64||h<64||(bits!=24&&bits!=32)||fmt.biCompression!=BI_RGB)return 4;
    printf("DirectShow %d x %ld RGB%d. Expected RG/BY and BG/RY in display order.\n",w,fmt.biHeight,bits);
    CHECK(IMediaControl_Run(control));
    int red=0,blue=0;
    char seen[5]="????";
    for(int i=0;i<120 && !(red&&blue);i++){
        Sleep(40);
        long size=0;
        if(FAILED(g->v->read(g,&size,NULL))||size<((w*(bits/8)+3)&~3)*h)continue;
        unsigned char *data=malloc(size);
        if(!data)return 4;
        if(SUCCEEDED(g->v->read(g,&size,(long*)data))){
            char c[5]={patch(data,&fmt,w/4,h/4),patch(data,&fmt,3*w/4,h/4),
                patch(data,&fmt,w/4,3*h/4),patch(data,&fmt,3*w/4,3*h/4),0};
            if(strcmp(c,seen)!=0){
                printf("Received %c%c/%c%c\n",c[0],c[1],c[2],c[3]);
                memcpy(seen,c,5);
            }
            if(!strcmp(c,"RGBY"))red++;
            if(!strcmp(c,"BGRY"))blue++;
        }
        free(data);
    }
    printf("Correctly oriented samples per pattern: %d / %d\n",red,blue);
    CHECK(IMediaControl_Stop(control));
    IMediaControl_Release(control);
    ICaptureGraphBuilder2_Release(builder);
    IGraphBuilder_Release(graph);
    IUnknown_Release((IUnknown*)g);
    IBaseFilter_Release(cam);
    IBaseFilter_Release(grab);
    IBaseFilter_Release(sink);
    IClassFactory_Release(f);
    CoUninitialize();
    return red&&blue?0:3;
}
