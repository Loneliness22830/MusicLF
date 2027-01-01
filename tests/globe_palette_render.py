"""Render the actual globe GLSL with Mesa/EGL and real Earth textures.
Run with moderngl, numpy, Pillow. No display/server or user files required.
"""
from pathlib import Path
import sys
import math
import struct
import numpy as np
from PIL import Image, ImageDraw

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import looks
import moderngl

def rgba(s):
    return tuple(int(s[i:i+2],16)/255 for i in (1,3,5)) + (1.,)

def render():
    ctx=moderngl.create_standalone_context(backend="egl",require=440)
    n=256
    frag=(SRC/"native/globe.frag").read_text()
    vertex="""#version 440
    layout(location=0) out vec2 uv;
    void main() {
      vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
      uv=vec2(p.x,1.-p.y); gl_Position=vec4(p*2.-1.,0.,1.);
    }"""
    prog=ctx.program(vertex_shader=vertex,fragment_shader=frag)
    vao=ctx.vertex_array(prog,[])
    fbo=ctx.simple_framebuffer((n,n),components=4)
    ubo=ctx.buffer(reserve=224);ubo.bind_to_uniform_block(0)
    for i,file in enumerate(("earth.png","region.png","borders.png"),1):
        im=Image.open(SRC/"native"/file).convert("RGB")
        tex=ctx.texture(im.size,3,im.tobytes());tex.build_mipmaps();tex.use(i)
        if i==1: earth=tex
        elif i==2: reg=tex
        else: borders=tex
    result={}
    profiles=[]
    for key in looks.LOOKS:
        for dark in (True,False):
            t=looks.tokens(key,dark)
            assert all(t[x].startswith("#") and len(t[x])==7 for x in ("ga","gm","gb"))
            assert tuple(t[x] for x in ("ga","gm","gb")) not in profiles
            profiles.append(tuple(t[x] for x in ("ga","gm","gb")))
            for day in (False,True):
                for flat in (False,True):
                    buf=struct.pack("56f",*([0.]*16),1.,96.,3.,float(day),float(flat),1.,
                                    2. if key=="neon" else float(t["globe"]),t["gk"],1.,0.,
                                    n,n,n/2,n/2,math.radians(21),math.radians(28),
                                    *rgba(t["nbg"]),*rgba(t["ga"]),*rgba(t["gm"]),*rgba(t["gb"]),*rgba(t["nacc"]),.72,0.,0.,0.)
                    ubo.write(buf);fbo.use();vao.render(vertices=3)
                    img=Image.frombytes("RGBA",(n,n),fbo.read(components=4)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    a=np.asarray(img)[:,:,:3].astype(float)
                    yy,xx=np.indices((n,n));mask=(xx-n/2)**2+(yy-n/2)**2<80**2
                    if flat:mask=(abs(xx-n/2)<95)&(abs(yy-n/2)<45)
                    l=a[mask].mean(axis=1)
                    assert np.percentile(l,95)-np.percentile(l,5)>9,(key,dark,day,flat,l.min(),l.max())
                    assert np.mean(l>215)<.012,(key,dark,day,flat,"blown highlights")
                    assert (a[mask].max(axis=1)>35).mean()>(.20 if key=="brut" else .88),(key,dark,day,flat,"too dark")
                    if not flat:result[key,dark,day]=img.convert("RGB")
        print(key,"OK")
    # Verify a detailed geographic view is not broken by additional uniforms.
    t=looks.tokens("clay",False)
    buf=struct.pack("56f",*([0.]*16),1.,800.,3.,1.,0.,1.,1.,t["gk"],8.,1.,n,n,n/2,n/2,
                    math.radians(31),math.radians(49),*rgba(t["nbg"]),*rgba(t["ga"]),*rgba(t["gm"]),*rgba(t["gb"]),*rgba(t["nacc"]),.72,0.,0.,0.)
    ubo.write(buf);fbo.use();vao.render(vertices=3)
    img=Image.frombytes("RGBA",(n,n),fbo.read(components=4))
    assert np.asarray(img)[:,:,:3].std()>7
    for dark in (True,False):
        out=Image.new("RGB",(n*4,(n+26)*6),"#131723");draw=ImageDraw.Draw(out)
        for i,key in enumerate(looks.LOOKS):
            for day in [False,True]:
                j=i*2+day;x=j%4*n;y=j//4*(n+26)
                out.paste(result[key,dark,day],(x,y));draw.text((x+8,y+n+5),f"{key} / {'day' if day else 'night'}",fill="white")
        out.save(f"/tmp/mlf-globe-{'dark' if dark else 'light'}.jpg",quality=90)
    print("OK: every style × both app themes × day/night × globe/flat, detail zoom; real GLSL rendered without overexposed surfaces.")
if __name__=="__main__":render()
