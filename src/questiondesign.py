"""Local, deterministic visual templates for the daily question. No model/network
or media uploads until the user/scheduler explicitly chooses to send.
"""
import io
import math
import random
import re
from pathlib import Path

from poster import BASE
from imagecards import font, _rgb, _gradient, _mix

BG_FILE = BASE / "question_bg.jpg"
FORMATS = {"text": "Текст", "photo": "Фото", "gif": "GIF-анімація", "sticker": "Стікер WebP"}
SIZES = {"square720": (720, 720), "square1080": (1080, 1080), "portrait": (1080, 1350),
         "story": (1080, 1920), "landscape": (1280, 720), "wide": (1920, 1080), "custom": None}
from questioncatalog import STYLES, PALETTES, LAYOUTS, GENRE_NAMES as GENRES

ANIMATIONS = {"pulse": "М’яке дихання", "orbit": "Рух акцентів", "glow": "Пульс кольору",
              "drift":"Плавне зміщення","spark":"Мерехтіння"}
# Presets define background, main text, accent. All have strong readable contrast.
STYLE_COLORS = {
    "classic":((15,16,28),(250,249,255),(124,92,255)),
    "neon":((15,16,28),(250,249,255),(201,72,255)),
    "minimal":((15,16,28),(250,249,255),(80,155,225)),
    "vinyl":((15,16,28),(250,249,255),(55,201,205)),
    "paper":((248,242,231),(28,29,38),(145,87,54)),
    "aurora":((12,26,42),(235,255,250),(78,220,173)),
    "moon":((14,18,40),(240,244,255),(145,169,238)),
    "sunset":((40,23,43),(255,239,222),(255,150,98)),
    "ocean":((6,32,49),(226,250,252),(51,181,215)),
    "cassette":((33,29,27),(251,237,216),(226,134,73)),
    "editorial":((246,246,240),(30,38,45),(39,100,123)),
    "grid":((11,23,29),(235,250,248),(91,213,177)),
    "botanical":((233,241,226),(27,52,39),(67,119,78)),
    "rose":((55,23,43),(255,237,243),(239,137,174)),
    "noir":((17,17,21),(246,245,240),(160,164,178)),
    "cosmic":((18,14,43),(239,237,255),(170,119,248)),
    "wave":((14,23,43),(236,246,255),(82,190,243)),
    "polaroid":((252,243,229),(47,42,37),(172,102,75)),
}
PALETTE_COLORS = {
    "midnight":((18,19,42),(243,240,255),(138,115,255)),
    "sunrise":((59,29,34),(255,242,223),(255,174,99)),
    "pastel":((245,230,246),(42,35,61),(151,89,167)),
    "mono":((24,25,28),(245,245,244),(176,178,184)),
    "sea":((11,45,56),(234,255,252),(53,208,204)),
    "forest":((17,43,31),(241,249,229),(125,199,112)),
    "berry":((53,21,45),(255,235,245),(240,116,176)),
    "gold":((35,29,19),(251,242,220),(222,177,83)),
    "ice":((222,240,248),(25,51,75),(61,131,192)),
}
EXT = {"photo": "png", "gif": "gif", "sticker": "webp"}
# The outer cutout and frame share one rounded geometry. The frame is inset
# far enough to remain on fully opaque pixels, including all four corners.
STICKER_INSET = 10
STICKER_RADIUS = 40
STICKER_FRAME_GAP = 6


def kind(settings):
    return settings.get("q_format") or ("photo" if settings.get("q_image", True) else "text")


def dimensions(settings, fmt=None):
    fmt = fmt or kind(settings)
    if fmt == "text":
        return 0, 0
    if fmt == "sticker":
        return 512, 512
    size = SIZES.get(settings.get("q_size", "square1080"))
    if size is None:
        size = (max(320, min(2048, int(settings.get("q_width", 1080)))),
                max(320, min(2048, int(settings.get("q_height", 1080)))))
    if fmt == "gif" and max(size) > 720:
        k = 720 / max(size)
        return max(96, round(size[0] * k)), max(96, round(size[1] * k))
    return tuple(size)


def caption(genre, text, s):
    result = str(s.get("q_caption", "")).strip()
    brand = (str(s.get("q_brand", "")).strip() or s.get("sig_text") or "Music L.F.")
    for key, val in (("{question}", text), ("{genre}", GENRES.get(genre, "")), ("{brand}", brand)):
        result = result.replace(key, val)
    # Telegram media caption limit is 1024 characters. Do not silently truncate.
    if len(result) > 1000:
        raise ValueError("Підпис із підстановками довший за 1000 символів.")
    return result


def _save(img, fmt, **opts):
    out = io.BytesIO()
    img.save(out, fmt, **opts)
    return out.getvalue()


def _wrap(draw, text, fnt, width):
    """Even an unspaced long word gets split so text never crosses the border."""
    lines = []
    for para in str(text).splitlines():
        cur = ""
        for word in para.split():
            trial = (cur + " " + word).strip()
            if draw.textlength(trial, font=fnt) <= width:
                cur = trial
                continue
            if cur:
                lines.append(cur)
                cur = ""
            # Split an overlong token into chunks.
            for ch in word:
                if cur and draw.textlength(cur + ch, font=fnt) > width:
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
        if cur:
            lines.append(cur)
    return lines or [""]


def _text_color(s, style, acc):
    palette = s.get("q_palette", "preset")
    background,ink,standard=STYLE_COLORS.get(style,STYLE_COLORS["classic"])
    if palette == "custom":
        return _rgb(s.get("q_bg_color"), background), _rgb(s.get("q_text_color"), ink), _rgb(s.get("q_accent"), acc)
    if palette == "theme":
        return background, ink, _rgb(s.get("accent"), standard)
    return PALETTE_COLORS.get(palette,(background,ink,standard))


def _base(s, style, w, h):
    from PIL import Image, ImageOps

    bg, ink, acc = _text_color(s, style, (124,92,255))
    if style in ("classic","neon","vinyl","aurora","moon","sunset","ocean","rose","cosmic","wave","noir"):
        strength=.28 if style in ("neon","aurora","sunset") else .20
        base = _gradient(w, h, _mix(bg, acc, strength), bg)
    else:
        base = Image.new("RGB", (w, h), bg)
    if s.get("q_use_bg"):
        if not BG_FILE.is_file():
            raise ValueError("Обрано власне тло, але файл не знайдено. Завантаж зображення або вимкни тло.")
        with Image.open(BG_FILE) as pic:
            base = ImageOps.fit(pic.convert("RGB"), (w,h), method=Image.Resampling.LANCZOS)
        base = Image.blend(base, Image.new("RGB",(w,h),bg), int(s.get("q_bg_dim",55))/100)
    return base, bg, ink, acc


def _decor(base, style, acc, bg, s, progress=0.0, sticker=False):
    from PIL import ImageDraw, Image
    w,h=base.size;m=min(w,h)
    canvas=base.copy().convert("RGBA")
    deco=Image.new("RGBA",(w,h));d=ImageDraw.Draw(deco)
    thickness=max(1,int(m*.004))
    power=int(s.get("q_decor",75))/100
    anim=s.get("q_animation","pulse")
    phase=math.pi*2*progress
    pulse=(.5+.5*math.sin(phase)) if anim=="pulse" else (
        (.5+.5*math.sin(phase))**2 if anim=="glow" else (
        .25+.75*(.5+.5*math.sin(phase*3))**4 if anim=="spark" else .5))
    shift=int(m*(.035 if anim=="drift" else .07)*math.sin(phase)) if anim in ("orbit","drift") else 0
    # Lightweight deterministic ornaments. Keep text as a separate upper layer.
    def ink(alpha):
        return (*acc,max(0,min(255,int(alpha*power))))
    def stroke(points,alpha=100,width=thickness):
        d.line([(round(x),round(y)) for x,y in points],fill=ink(alpha),width=width)
    def arc(box,start,end,alpha=90,width=thickness):
        d.arc(tuple(round(v) for v in box),start,end,fill=ink(alpha),width=width)
    if style == "neon":
        for i in range(4):
            k=int(m*(.12+i*.045));r=int(m*(.39+i*.06))
            x=w-r+k+shift;y=-r+k
            d.ellipse((x,y,x+2*r,y+2*r),outline=(*acc,int((66+i*8+50*pulse)*power)),width=max(1,thickness))
        d.line([(int(w*.07),int(h*.09)),(int(w*.20+shift),int(h*.09))],fill=(*acc,int(180*power)),width=thickness)
    elif style == "vinyl":
        x=w-int(m*.12)+shift;y=int(h*.13);r=int(m*.48)
        for i in range(7):
            z=max(1,r-int(m*.045*i))
            d.ellipse((x-z,y-z,x+z,y+z),outline=(*acc,int((45+33*pulse)*power)),width=thickness)
        d.ellipse((x-m*.065,y-m*.065,x+m*.065,y+m*.065),fill=(*acc,int(70*power)))
    elif style == "paper":
        d.line((m*.075,m*.075,w-m*.075,m*.075),fill=(*acc,int(120*power)),width=thickness)
        d.line((m*.075,h-m*.075,w-m*.075,h-m*.075),fill=(*acc,int(120*power)),width=thickness)
    elif style == "classic":
        d.text((w-int(m*.25),int(h*.035)),"“",font=font(int(m*.19),True),fill=(*acc,int((65+45*pulse)*power)))
    elif style == "minimal":
        d.rounded_rectangle((int(w*.09),int(h*.11),int(w*.09+m*.09),int(h*.11+m*.008)),radius=2,fill=(*acc,int(210*power)))
    elif style == "aurora":
        for j in range(6):
            points=[(w*i/40,h*.10+m*.055*j+m*.085*math.sin(i/40*math.tau+phase*.15+j*.32)+shift*.3) for i in range(41)]
            stroke(points,28+j*9,max(1,thickness*2))
    elif style == "moon":
        x=w-m*.19+shift;y=m*.14;r=m*.075
        d.ellipse((x-r,y-r,x+r,y+r),fill=ink(105+35*pulse))
        d.ellipse((x-r*.40,y-r*1.15,x+r*1.15,y+r*.42),fill=(*bg,255))
        for i in range(9):
            x=w*(.45+((i*37)%49)/100);y=m*(.08+((i*19)%24)/100)
            if i%2: stroke([(x-m*.006,y),(x+m*.006,y)],70)
            stroke([(x,y-m*.006),(x,y+m*.006)],75)
    elif style == "sunset":
        x=w-m*.19+shift;y=m*.16;r=m*.10
        d.ellipse((x-r,y-r,x+r,y+r),fill=ink(50+50*pulse))
        for i in range(5):
            y=h-m*(.075+i*.035)
            stroke([(m*.06,y),(w-m*.06,y)],35+i*7)
    elif style == "ocean":
        for j in range(5):
            pts=[(w*i/50,h-m*.09-j*m*.035+math.sin(i/50*math.tau*1.4+j*.55+phase*.12)*m*.022) for i in range(51)]
            stroke(pts,43+j*12)
    elif style == "cassette":
        x=w-m*.17;y=m*.14;r=m*.049
        for xx in (x-r*1.45,x+r*1.45):
            d.ellipse((xx-r,y-r,xx+r,y+r),outline=ink(120),width=thickness)
            d.ellipse((xx-r*.28,y-r*.28,xx+r*.28,y+r*.28),fill=ink(110))
            for i in range(6):
                a=phase+i*math.tau/6
                stroke([(xx+math.cos(a)*r*.42,y+math.sin(a)*r*.42),(xx+math.cos(a)*r*.85,y+math.sin(a)*r*.85)],92)
        stroke([(m*.07,h-m*.08),(w-m*.07,h-m*.08)],65)
    elif style == "editorial":
        d.rectangle((m*.07,m*.075,m*.085,m*.19),fill=ink(180))
        stroke([(m*.10,m*.085),(w-m*.09,m*.085)],100)
        stroke([(m*.09,h-m*.075),(w-m*.09,h-m*.075)],85)
        for i in range(4):
            d.rectangle((w-m*(.09+i*.022),m*.11,w-m*(.078+i*.022),m*.14),fill=ink(80+i*20))
    elif style == "grid":
        step=max(8,int(m*.055));x0=int(w*.58)
        for x in range(x0,w,step):stroke([(x,m*.065),(x,h-m*.065)],25)
        for y in range(int(m*.065),h,step):stroke([(x0,y),(w-m*.065,y)],25)
        for j in range(4):
            x=w-m*.09-j*m*.07; y=m*.13+shift*.3
            stroke([(x-m*.012,y),(x+m*.012,y)],90)
            stroke([(x,y-m*.012),(x,y+m*.012)],90)
    elif style == "botanical":
        for j in range(2):
            x=w-m*(.12+j*.045);y=m*.045
            pts=[(x-m*.15*i/20,y+m*.32*i/20) for i in range(21)]
            stroke(pts,100)
            for i in range(1,5):
                xx=x-m*.15*i/5;yy=y+m*.32*i/5
                d.ellipse((xx-m*.046,yy-m*.023,xx+m*.008,yy+m*.020),fill=ink(42+j*13))
                d.ellipse((xx,yy-m*.035,xx+m*.049,yy+m*.008),outline=ink(80),width=thickness)
    elif style == "rose":
        for i in range(5):
            x=w-m*.10; y=m*.02
            r=m*(.18+i*.085)
            arc((x-r,y-r,x+r,y+r),35,196,65+i*9)
        for i in range(3):
            stroke([(m*.07,h-m*(.09+i*.016)),(m*.19+i*m*.04,h-m*(.09+i*.016))],80)
    elif style == "noir":
        d.polygon([(w*.70,0),(w,0),(w,h*.50)],fill=ink(25))
        d.polygon([(0,h*.74),(0,h),(w*.27,h)],fill=ink(15))
        stroke([(m*.075,m*.075),(m*.19,m*.075)],160,width=max(2,thickness*2))
    elif style == "cosmic":
        for i in range(18):
            x=w*(.12+((i*37)%79)/100);y=m*(.075+((i*53)%28)/100)
            r=m*(.0025+(i%3)*.0015)
            d.ellipse((x-r,y-r,x+r,y+r),fill=ink(45+(i%4)*18+25*pulse))
        x=w-m*.17+shift;y=m*.16
        for i in range(3):
            r=m*(.08+i*.035)
            d.ellipse((x-r,y-r*.45,x+r,y+r*.45),outline=ink(64+i*10),width=thickness)
    elif style == "wave":
        x0=m*.075;span=w-2*x0;y=h-m*.12
        for j in range(3):
            pts=[]
            for i in range(81):
                t=i/80;envelope=math.sin(math.pi*t)
                amp=m*.034*(.6+.35*pulse)
                pts.append((x0+span*t,y+j*m*.016+amp*envelope*math.sin(t*math.tau*3+phase+j*.5)))
            stroke(pts,65+j*18)
    elif style == "polaroid":
        f=m*.075;z=m*.06
        for x, y, sx, sy in ((f,f,1,1),(w-f,f,-1,1),(f,h-f,1,-1),(w-f,h-f,-1,-1)):
            stroke([(x+sx*z,y),(x,y),(x,y+sy*z)],105)
        for i in range(3):
            d.ellipse((w-m*.20+i*m*.035,m*.085,w-m*.19+i*m*.035,m*.095),fill=ink(90))
    if s.get("q_border",True):
        edge=STICKER_INSET+STICKER_FRAME_GAP if sticker else int(m*.025)
        radius=STICKER_RADIUS-STICKER_FRAME_GAP if sticker else int(m*.04)
        d.rounded_rectangle((edge,edge,w-edge-1,h-edge-1),radius=radius,
                            outline=(*acc,int((95+35*pulse)*power)),width=thickness)
    return Image.alpha_composite(canvas,deco)


def _layout_text(w,h,genre,text,s,ink,acc,bg):
    from PIL import Image, ImageDraw
    m=min(w,h);pad=max(12,int(m*(s.get("q_margin",9)/100)))
    layer=Image.new("RGBA",(w,h));d=ImageDraw.Draw(layer)
    box_width=w-pad*2
    heading=str(s.get("q_title","ПИТАННЯ ДНЯ")).strip() if s.get("q_header",True) else ""
    if s.get("q_genre",False) and GENRES.get(genre):
        heading=(heading+" · "+GENRES[genre]).strip(" ·")
    brand=str(s.get("q_brand","")).strip() or s.get("sig_text") or "Music L.F."
    brand=brand if s.get("q_footer",True) else ""
    centered=s.get("q_align","left")=="center"
    bold=s.get("q_weight","bold")=="bold"
    layout=s.get("q_layout","balanced")
    def draw_line(line, y, fnt, color, left=pad):
        x=(w-d.textlength(line,font=fnt))/2 if centered else left
        d.text((round(x),round(y)),line,font=fnt,fill=color)
    top=pad+int(h*.06);bottom=h-pad
    if heading:
        hs=max(10,int(m*(.045 if layout=="headline" else .034)));hf=font(hs,True)
        while hs>10 and d.textlength(heading,font=hf)>box_width:
            hs-=1;hf=font(hs,True)
        if d.textlength(heading,font=hf)>box_width:
            while heading and d.textlength(heading+"…",font=hf)>box_width:heading=heading[:-1]
            heading+="…"
        draw_line(heading,top,hf,(*_mix(acc,ink,.38),255))
        top+=int(hs*1.8)+int(m*.045)
    if brand:
        bs=max(10,int(m*.03));bf=font(bs,True)
        while bs>10 and d.textlength(brand,font=bf)>box_width:
            bs-=1;bf=font(bs,True)
        if d.textlength(brand,font=bf)>box_width:
            while brand and d.textlength(brand+"…",font=bf)>box_width:brand=brand[:-1]
            brand+="…"
        draw_line(brand,bottom-bs*1.25,bf,(*ink,225))
        bottom-=int(bs*1.6)+int(m*.035)
    # Adaptive size: preserves all question words on portrait, landscape and stickers.
    body=text.strip()
    size=max(12,int(m*(.084 if layout=="headline" else .069)*s.get("q_font_scale",100)/100))
    panel_gap=min(max(10,int(m*.035)),max(0,(bottom-top)//10)) if layout=="panel" else 0
    body_pad=pad+panel_gap
    body_width=w-body_pad*2
    limit=max(14,bottom-top-panel_gap*2)
    while True:
        bf=font(size,bold)
        lines=_wrap(d,body,bf,body_width)
        line_height=max(1,int(size*1.33))
        if len(lines)*line_height<=limit or size<=11:
            break
        size-=max(1,int(m*.003))
    if len(lines)*line_height>limit:
        raise ValueError("Питання не вміщується: скороти текст або збільш розмір картки.")
    height=len(lines)*line_height
    free=max(0,limit-height)
    fraction=0 if layout=="top" else 1 if layout=="bottom" else .35 if layout=="headline" else .5
    y=top+panel_gap+free*fraction
    if layout=="panel":
        panel_fill=_mix(bg,acc,.10)
        d.rounded_rectangle((pad,round(y-panel_gap),w-pad-1,round(y+height+panel_gap-1)),
                            radius=max(6,int(m*.027)),fill=(*panel_fill,222),
                            outline=(*acc,90),width=max(1,int(m*.003)))
    for line in lines:
        draw_line(line,y,bf,(*ink,255),body_pad)
        y+=line_height
    return layer


def _sticker_mask(w,h):
    from PIL import Image, ImageDraw
    scale=4
    mask=Image.new("L",(w*scale,h*scale))
    edge=STICKER_INSET
    ImageDraw.Draw(mask).rounded_rectangle(
        (edge*scale,edge*scale,(w-edge)*scale-1,(h-edge)*scale-1),
        radius=STICKER_RADIUS*scale,fill=255)
    return mask.resize((w,h),Image.Resampling.LANCZOS)


def render(genre, text, settings, fmt=None):
    """Return exact media payload plus lightweight visual preview. Raises on invalid layout."""
    from PIL import Image
    fmt=fmt or kind(settings)
    if fmt not in FORMATS:
        raise ValueError("Невідомий формат питання.")
    text=str(text).strip()
    if not text or len(text)>500:
        raise ValueError("Введи від 1 до 500 символів питання.")
    if fmt=="text":
        return {"kind":fmt,"data":None,"preview":None,"width":0,"height":0,"style":"text","caption":""}
    w,h=dimensions(settings,fmt)
    style=settings.get("q_style","classic")
    if style=="random":
        style=random.choice([k for k in STYLES if k!="random"])
    if style not in STYLES:
        style="classic"
    base,bg,ink,acc=_base(settings,style,w,h)
    text_layer=_layout_text(w,h,genre,text,settings,ink,acc,bg)
    def frame(frac):
        return Image.alpha_composite(_decor(base,style,acc,bg,settings,frac,sticker=fmt=="sticker"),text_layer)
    im=frame(0)
    if fmt=="photo":
        data=_save(im.convert("RGB"),"PNG",optimize=True)
    elif fmt=="sticker":
        # Telegram static stickers: square 512 px with transparent rounded corners.
        im.putalpha(_sticker_mask(w,h))
        data=_save(im,"WEBP",lossless=True,method=4)
        if len(data)>512*1024:
            data=_save(im,"WEBP",quality=85,method=4)
        if len(data)>512*1024:
            raise ValueError("Стікер завеликий для Telegram: спробуй простіше тло.")
        # Decode the actual upload, including any lossy WebP fallback, so the
        # live preview exactly matches Telegram's transparent card.
        with Image.open(io.BytesIO(data)) as packed:
            im=packed.convert("RGBA")
    else:
        fps=max(4,min(8,int(settings.get("q_gif_fps",6))))
        duration=max(2,min(5,int(settings.get("q_gif_seconds",3))))
        count=fps*duration
        # Small bounded frame count and palette; no video/audio processing dependency.
        frames=[frame(i/count).convert("RGB").quantize(colors=128) for i in range(count)]
        data=_save(frames[0],"GIF",save_all=True,append_images=frames[1:],duration=round(1000/fps),loop=0,optimize=True)
        if len(data)>15*1024*1024:
            raise ValueError("GIF завеликий: зменш розмір або тривалість.")
    # The preview is a bounded rendering of the exact final payload.
    thumb=im.copy();thumb.thumbnail((540,540),Image.Resampling.LANCZOS)
    preview=_save(thumb,"PNG")
    # GIF preview: retain a short animation using the same generated frames.
    if fmt=="gif":
        tiny=[]
        for f in frames:
            t=f.convert("RGB");t.thumbnail((400,400),Image.Resampling.LANCZOS)
            tiny.append(t.quantize(colors=96))
        preview=_save(tiny[0],"GIF",save_all=True,append_images=tiny[1:],duration=round(1000/fps),loop=0,optimize=True)
    return {"kind":fmt,"data":data,"preview":preview,"width":w,"height":h,"style":style,
            "filename":"question."+EXT[fmt],"caption":caption(genre,text,settings) if fmt in ("photo","gif") else ""}
