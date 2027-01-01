"""Compare actual globe GLSL under EGL. Supply a previous fragment shader path.
The wall times are software-renderer measurements, never Windows/GPU claims.
Usage: PYTHONPATH=... python tests/globe_performance_render.py old-globe.frag
"""
from pathlib import Path
import sys,struct,time,math,statistics
import numpy as np
from PIL import Image
import moderngl
SRC=Path(__file__).resolve().parents[1]/"src"
sys.path.insert(0,str(SRC))
import looks
from globe_palette_render import rgba
def run(old):
    ctx=moderngl.create_standalone_context(backend="egl",require=440)
    print("Renderer:",ctx.info["GL_RENDERER"])
    vertex="""#version 440
    layout(location=0) out vec2 uv;
    void main() { vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=vec2(p.x,1.-p.y); gl_Position=vec4(p*2.-1.,0.,1.); }"""
    progs=[]
    for frag in [old,(SRC/"native/globe.frag").read_text()]:
        prog=ctx.program(vertex_shader=vertex,fragment_shader=frag)
        progs.append(ctx.vertex_array(prog,[]))
    w,h=640,400
    fbo=ctx.simple_framebuffer((w,h),components=4);fbo.use()
    ubo=ctx.buffer(reserve=224);ubo.bind_to_uniform_block(0)
    textures=[]
    for i,file in enumerate(("earth.png","region.png","borders.png"),1):
        im=Image.open(SRC/"native"/file).convert("RGB")
        tex=ctx.texture(im.size,3,im.tobytes());tex.build_mipmaps();tex.use(i);textures.append(tex)
    t=looks.tokens("clay",False)
    def render(vao,r,flat,day,zoom,det,lon,lat,q):
        times=[]
        # Keep view fixed for pixel comparison; warm shader and each texture.
        for _ in range(9):
            ubo.write(struct.pack("56f",*([0.]*16),1.,float(r),3.,float(day),float(flat),1.,1.,t["gk"],float(zoom),float(det),
                     w,h,w/2,h/2,math.radians(lon),math.radians(lat),*rgba(t["nbg"]),*rgba(t["ga"]),*rgba(t["gm"]),*rgba(t["gb"]),*rgba(t["nacc"]),float(q),0.,0.,0.))
            start=time.perf_counter();vao.render(vertices=3);ctx.finish();times.append((time.perf_counter()-start)*1000)
        raw=np.asarray(Image.frombytes("RGBA",(w,h),fbo.read(components=4))).astype(np.float32)
        return statistics.median(times[2:]),raw
    cases=[
        ("world",145,False,False,1,0,21,28,.72),
        ("world-high",145,False,False,1,0,21,28,1.),
        ("drag-eco",145,False,True,1,0,90,22,.48),
        ("map",145,True,False,1,0,21,28,.72),
        ("zoom2",290,False,True,2,0,21,28,.55),
        ("Ukraine",1120,False,True,8,1,31,49,.72),
    ]
    yy,xx=np.indices((h,w))
    for name,r,flat,day,zoom,det,lon,lat,q in cases:
        args=(r,flat,day,zoom,det,lon,lat,q)
        a,x=render(progs[0],*args);b,y=render(progs[1],*args)
        mask=((xx-w/2)**2+(yy-h/2)**2<r**2*.9) if not flat else ((abs(xx-w/2)<1.2*r)&(abs(yy-h/2)<.58*r))
        diff=np.abs(x[mask,:3]-y[mask,:3])
        print(f"{name:12} old={a:.2f}ms new={b:.2f}ms ratio={a/b:.2f}x mean pixel change={diff.mean():.1f}/255")
        assert diff.mean()<18, name
        assert np.mean(y[mask,:3].mean(axis=1)>215)<.012,name
        # Save side-by-side for visual verification.
        out=Image.new("RGB",(w*2,h));out.paste(Image.fromarray(x.astype(np.uint8)).convert("RGB"),(0,0));out.paste(Image.fromarray(y.astype(np.uint8)).convert("RGB"),(w,0))
        out.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(f"/tmp/mlf-globe-perf-{name}.jpg",quality=90)
if __name__=="__main__":run(Path(sys.argv[1]).read_text())
