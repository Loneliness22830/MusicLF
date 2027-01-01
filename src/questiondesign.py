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
STYLES = {"classic": "Класика", "neon": "Неон", "minimal": "Мінімалізм", "vinyl": "Музичний вініл",
          "paper": "Світла листівка", "random": "Випадковий стиль"}
ANIMATIONS = {"pulse": "М’яке дихання", "orbit": "Рух акцентів", "glow": "Пульс кольору"}
GENRES = {"love": "Кохання", "deep": "Роздуми", "music": "Музика", "dream": "Мрії", "custom": "Власне питання"}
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
    light = style == "paper"
    background = (248, 242, 231) if light else (15, 16, 28)
    ink = (28, 29, 38) if light else (250, 249, 255)
    if palette == "custom":
        return _rgb(s.get("q_bg_color"), background), _rgb(s.get("q_text_color"), ink), _rgb(s.get("q_accent"), acc)
    if palette == "theme":
        return background, ink, _rgb(s.get("accent"), acc)
    return background, ink, {"classic": (124,92,255), "neon": (201,72,255), "minimal": (80,155,225),
                             "vinyl": (55,201,205), "paper": (145,87,54)}.get(style, acc)


def _base(s, style, w, h):
    from PIL import Image, ImageOps

    bg, ink, acc = _text_color(s, style, (124,92,255))
    if style in ("classic", "neon", "vinyl"):
        base = _gradient(w, h, _mix(bg, acc, .28 if style == "neon" else .20), bg)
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
    pulse=(.5+.5*math.sin(phase)) if anim in ("pulse","glow") else .5
    shift=int(m*.07*math.sin(phase)) if anim=="orbit" else 0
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
    if s.get("q_border",True):
        edge=STICKER_INSET+STICKER_FRAME_GAP if sticker else int(m*.025)
        radius=STICKER_RADIUS-STICKER_FRAME_GAP if sticker else int(m*.04)
        d.rounded_rectangle((edge,edge,w-edge-1,h-edge-1),radius=radius,
                            outline=(*acc,int((95+35*pulse)*power)),width=thickness)
    return Image.alpha_composite(canvas,deco)


def _layout_text(w,h,genre,text,s,ink,acc):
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
    def draw_line(line, y, fnt, color):
        x=(w-d.textlength(line,font=fnt))/2 if centered else pad
        d.text((round(x),round(y)),line,font=fnt,fill=color)
    top=pad+int(h*.06);bottom=h-pad
    if heading:
        hs=max(10,int(m*.034));hf=font(hs,True)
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
    size=max(12,int(m*.069*s.get("q_font_scale",100)/100))
    limit=max(14,bottom-top)
    while True:
        bf=font(size,bold)
        lines=_wrap(d,body,bf,box_width)
        line_height=max(1,int(size*1.33))
        if len(lines)*line_height<=limit or size<=11:
            break
        size-=max(1,int(m*.003))
    if len(lines)*line_height>limit:
        raise ValueError("Питання не вміщується: скороти текст або збільш розмір картки.")
    y=top+(limit-len(lines)*line_height)/2
    for line in lines:
        draw_line(line,y,bf,(*ink,255))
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
    text_layer=_layout_text(w,h,genre,text,settings,ink,acc)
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
