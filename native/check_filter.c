// Local DirectShow graph test. Loads the unregistered filter by absolute path,
// receives frames through the Windows sample grabber and checks their colours.
#define COBJMACROS
#include <windows.h>
#include <dshow.h>
#include <stdio.h>
static GUID source={0x5c2cd55c,0x92ad,0x4999,{0x86,0x66,0x91,0x2b,0xd3,0xe7,0,0x10}};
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
    CHECK(IMediaControl_Run(control));
    int red=0,blue=0;
    for(int i=0;i<120 && !(red&&blue);i++){
        Sleep(40);
        long size=0;
        if(FAILED(g->v->read(g,&size,NULL))||size<12)continue;
        unsigned char *data=malloc(size);
        if(SUCCEEDED(g->v->read(g,&size,(long*)data))){
            int pos=0,neg=0;
            for(long j=0;j<size-4;j+=12){
                if(data[j+2]>200&&data[j]<25)pos++;
                if(data[j]>200&&data[j+2]<25)neg++;
            }
            if(pos>size/120)red++;
            if(neg>size/120)blue++;
        }
        free(data);
    }
    printf("DirectShow samples with red / blue signal: %d / %d\n",red,blue);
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
