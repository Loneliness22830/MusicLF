"""Daily question templates, exact preview sending, no accidental public schedule; no live Telegram."""
import io
import json
import hashlib
import os
import sys
import tempfile
import time
from datetime import datetime,timedelta
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PIL import Image, ImageDraw, ImageChops
from PySide6.QtCore import QCoreApplication,QEvent,QUrl,QPointF,Qt
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtGui import QWindow
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def run(folder):
    src=Path(__file__).resolve().parents[1]/"src"
    native=src/"native";sys.path[:0]=[str(native),str(src)]
    os.environ["MLF_ACCOUNT_DIR"]=str(folder)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=folder,folder/"queue",folder/"done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A
    import questiondesign as D
    import questions as Q
    import botconfig
    import chatbot
    import sender
    import settingsstudio
    import bridge
    assert A.sanitize({"q_image":False})["q_format"]=="text"
    assert A.sanitize({"q_target":"both"})["q_target"]=="both"
    # Exact old prefix, including legacy IDs, stays unchanged. Expansion is
    # deterministic, unique, grammatical question text, and all genres have content.
    assert Q.LEGACY_SIZE==1558 and len(Q.QUESTIONS)>=8300 and len(Q.GENRES)==14
    assert hashlib.sha256(json.dumps(Q.QUESTIONS[:Q.LEGACY_SIZE],ensure_ascii=False).encode()).hexdigest()=="9597d83d603270fbca2cba27a4bca7a1b4efcc4ef5ee9cdf3c82bf506f6b0a35"
    assert len({Q._norm_text(q) for _,q in Q.QUESTIONS})==len(Q.QUESTIONS)
    assert all(1<=len(q)<=500 for _,q in Q.QUESTIONS) and all(q.endswith("?") for _,q in Q.QUESTIONS[Q.LEGACY_SIZE:])
    assert all(Q.GENRE_COUNTS[g]>=300 for g in Q.GENRES)
    assert set(A.sanitize({"q_genres":["love","deep","music","dream"]})["q_genres"])==set(Q.GENRES)
    assert A.sanitize({"q_genres":["love"]})["q_genres"]==["love"]
    assert A.sanitize({"q_genres":["love","deep","music","dream"],"q_catalog_version":2})["q_genres"]==["love","deep","music","dream"]
    assert len(D.STYLES)-1==18 and len(D.PALETTES)==12 and len(D.LAYOUTS)==5 and len(D.ANIMATIONS)==5
    for key,options in (("q_style",D.STYLES),("q_palette",D.PALETTES),("q_layout",D.LAYOUTS),("q_animation",D.ANIMATIONS)):
        for value in options: assert A.sanitize({key:value})[key]==value
    # Migration keeps known prior use and does not mutate preview state.
    legacy={"n":1558,"seed":123,"used":[0,1,2]}
    options={"q_source":"cycle","q_genres":["love"]}
    stats=Q.statistics(options,legacy)
    assert stats["total"]==len(Q.QUESTIONS) and stats["used"]==3 and stats["cycle_used"]==3
    assert stats["remaining"]==stats["selected"]-3
    expected={Q._id(*Q.QUESTIONS[i]) for i in (0,1,2)}
    assert Q._rotation(legacy,options)[0]==expected
    # Inspect the complete candidate pool, not a probabilistic single draw.
    original_choice=Q.random.choice
    def checked_choice(rows):
        assert all(Q._canonical(*pair) not in expected for pair in rows)
        return rows[0]
    try:
        Q.random.choice=checked_choice
        Q.pick_question(options,legacy,preview=True)
    finally:
        Q.random.choice=original_choice
    # Old mixed mode stored stable IDs and had no numeric catalogue length.
    mixed={"q_source":"mixed","q_genres":["love"],"q_custom":"Унікальне власне питання?\nДруге власне питання?"}
    mixed_ids={Q._id(*Q.QUESTIONS[0]),Q._id("custom","Унікальне власне питання?")}
    mixed_old={"source":"mixed","used_ids":sorted(mixed_ids)}
    assert Q._rotation(mixed_old,mixed)[0]==mixed_ids
    assert Q.statistics(mixed,mixed_old)["selected_used"]==2
    try:
        Q.random.choice=lambda rows: next(pair for pair in rows if Q._canonical(*pair) not in mixed_ids)
        chosen=Q.pick_question(mixed,mixed_old)
        assert Q._canonical(*chosen[:2]) not in mixed_ids
        assert Q.statistics(mixed,chosen[2])["selected_used"]==3
    finally:
        Q.random.choice=original_choice
    g,question,same=Q.pick_question(options,legacy,preview=True)
    assert same==legacy and Q._canonical(g,question) not in Q._LEGACY_IDS[:3]
    g,question,updated=Q.pick_question(options,legacy)
    assert Q.statistics(options,updated)["used"]==4 and Q.statistics(options,updated)["sent_since_upgrade"]==1
    # Every item remains unique for a complete selected round; on round rollover
    # cumulative use remains, and another genre's usage is not discarded.
    options={"q_source":"cycle","q_genres":["friendship"]}
    selection=Q.choices(options)
    seen=set()
    state=updated
    for g,qtext in selection:
        picked,txt,state=Q.pick_question(options,state)
        uid=Q._canonical(picked,txt)
        assert uid not in seen
        seen.add(uid)
    stats=Q.statistics(options,state)
    assert stats["remaining"]==0 and stats["selected_used"]==len(selection)
    new,txt,rolled=Q.pick_question(options,state)
    assert Q.statistics(options,rolled)["cycle_used"]==1
    assert Q.statistics(options,rolled)["selected_used"]==len(selection)
    assert Q.statistics({"q_source":"cycle","q_genres":["love"]},rolled)["cycle_used"]==4
    assert Q.statistics(options,rolled)["sent_since_upgrade"]==len(selection)+2
    # Verified repeated delivery counts as an additional send, not a new unique library question.
    repeated=Q._mark_preview(options,rolled,new,txt)
    assert Q.statistics(options,repeated)["used"]==Q.statistics(options,rolled)["used"]
    assert Q.statistics(options,repeated)["sent_since_upgrade"]==Q.statistics(options,rolled)["sent_since_upgrade"]+1
    # Random mode tracks delivery even though it is permitted to repeat.
    random_options=dict(options,q_source="random")
    g,txt,rnd=Q.pick_question(random_options,legacy)
    assert Q.statistics(random_options,rnd)["sent_since_upgrade"]==1
    # Custom/mixed statistics remain distinct from the built-in catalogue.
    custom={"q_source":"custom","q_custom":"Унікальне власне питання?\nДругий власний варіант?"}
    g,txt,custom_state=Q.pick_question(custom,{})
    c=Q.statistics(custom,custom_state)
    assert c["selected"]==2 and c["selected_used"]==1 and c["used"]==0
    # A recent scenario variant is spaced away where another family is available.
    samples=[pair for pair in Q.QUESTIONS if pair[0]=="night" and pair in Q._FAMILY_IDS]
    family=Q._FAMILY_IDS[samples[0]]
    recent={"v":2,"recent_families":[family],"used_ids":[],"seen_ids":[]}
    pick=Q.pick_question({"q_source":"cycle","q_genres":["night"]},recent,preview=True)
    assert Q._FAMILY_IDS.get(pick[:2])!=family
    botconfig.token=lambda:"test-token"
    botconfig.target_channel=lambda x:"@main_test_channel" if x=="main" else "@staging_test_channel"
    botconfig.test_channel=lambda:"@staging_test_channel"
    botconfig.is_configured=lambda:True
    chatbot.admin_ids=lambda s:{123}
    calls=[]
    class Session:
        async def close(self):pass
    class FakeBot:
        session=Session()
        async def send_message(self,chat,text,**kw):calls.append(("text",chat,text,kw))
        async def send_photo(self,chat,file,**kw):calls.append(("photo",chat,file.data,kw))
        async def send_animation(self,chat,file,**kw):calls.append(("gif",chat,file.data,kw))
        async def send_sticker(self,chat,file,**kw):calls.append(("sticker",chat,file.data,kw))
    sender._make_bot=lambda:FakeBot()
    s=A.put(q_target="main",q_enabled=True,q_channel_auto=False,q_source="custom",q_custom="Перше питання?\nДруге питання?",q_times=["12:00"])
    for style in D.STYLES:
        r=D.render("music","Яка мелодія нагадує тобі про подорож?",dict(s,q_style=style,q_size="story"))
        assert Image.open(io.BytesIO(r["data"])).size==(1080,1920)
    for size,dim in D.SIZES.items():
        r=D.render("music","Яка пісня сьогодні?",dict(s,q_size=size,q_width=500,q_height=900))
        assert Image.open(io.BytesIO(r["data"])).size==(dim or (500,900))
    r=D.render("music","Яка пісня сьогодні?",dict(s,q_format="gif",q_style="neon",q_size="landscape",q_gif_seconds=2,q_gif_fps=4))
    im=Image.open(io.BytesIO(r["data"]))
    assert im.size==(720,405) and im.n_frames==8
    r=D.render("music","Яка пісня сьогодні?",dict(s,q_format="sticker"))
    im=Image.open(io.BytesIO(r["data"]))
    assert im.size==(512,512) and im.mode=="RGBA" and im.getpixel((0,0))[3]==0 and len(r["data"])<512*1024

    # All palette/layout variants render visibly different payloads and retain valid alpha borders.
    for key,options in (("q_palette",D.PALETTES),("q_layout",D.LAYOUTS)):
        hashes=set()
        for value in options:
            cfg=dict(s,q_format="sticker",q_style="neon",accent="#E34A25",q_bg_color="#0D3456",q_text_color="#FFFFFF",q_accent="#DDEE21")
            cfg[key]=value
            r=D.render("night","Яка музика підходить до тихої ночі?",cfg)
            im=Image.open(io.BytesIO(r["data"]))
            assert im.size==(512,512) and im.mode=="RGBA"
            hashes.add(hashlib.sha256(r["data"]).hexdigest())
        assert len(hashes)==len(options),(key,len(hashes),len(options))
    for animation in D.ANIMATIONS:
        r=D.render("music","Який трек обереш?",dict(s,q_format="gif",q_style="wave",q_animation=animation,q_size="square720",q_gif_seconds=2,q_gif_fps=4))
        im=Image.open(io.BytesIO(r["data"]));assert im.n_frames==8
    # Every point of the rounded sticker frame must sit within the opaque
    # cutout. Compare the decoded WebP with the border disabled on all styles;
    # all four curves and straight sides must be visibly present, not clipped.
    for style in (k for k in D.STYLES if k!="random"):
        opts=dict(s,q_format="sticker",q_style=style,q_palette="custom",
                  q_bg_color="#101827",q_accent="#37ABD9",q_decor=100)
        framed=D.render("love","Що б ти обрав(ла): кохати безмежно чи бути безмежно коханим(ою)?",dict(opts,q_border=True))
        plain=D.render("love","Що б ти обрав(ла): кохати безмежно чи бути безмежно коханим(ою)?",dict(opts,q_border=False))
        with Image.open(io.BytesIO(framed["data"])) as picture, Image.open(io.BytesIO(plain["data"])) as other:
            actual=picture.convert("RGBA")
            assert actual.size==(512,512) and actual.getpixel((0,0))[3]==0
            assert len(framed["data"])<=512*1024
            edge=D.STICKER_INSET+D.STICKER_FRAME_GAP
            expected=Image.new("L",(512,512))
            ImageDraw.Draw(expected).rounded_rectangle((edge,edge,511-edge,511-edge),
                radius=D.STICKER_RADIUS-D.STICKER_FRAME_GAP,outline=255,width=2)
            delta=ImageChops.difference(actual.convert("RGB"),other.convert("RGB"))
            for x,y in [(x,y) for y in range(512) for x in range(512) if expected.getpixel((x,y))]:
                assert actual.getpixel((x,y))[3]==255,(style,x,y,"border clipped by alpha")
                assert max(delta.getpixel((x,y)))>0,(style,x,y,"missing border")
            with Image.open(io.BytesIO(framed["preview"])) as prev:
                assert prev.size==actual.size and prev.convert("RGBA").tobytes()==actual.tobytes()
            if style=="neon":
                actual.save("/tmp/mlf-sticker-fixed.png")

    # Preview is send/rotation-free; confirmed delivery uses exact cached media, one use.
    st=A.load_state()
    p=Q.preview(s)
    assert p["ok"] and p["send_allowed"] and "@main_test_channel" in p["target"] and not calls
    assert A.load_state()==st
    try:Q.send_preview(p["id"],False);raise AssertionError("confirmation missed")
    except ValueError:pass
    exact=Q.PREVIEWS[p["id"]]["render"]["data"]
    assert Q.send_preview(p["id"],True)["ok"] and calls[-1][0:2]==("photo","@main_test_channel") and calls[-1][2]==exact
    try:Q.send_preview(p["id"],True);raise AssertionError("sent twice")
    except ValueError:pass
    assert len(calls)==1 and A.load_state()["q_state"]["used_ids"]
    # No public scheduled sending until separately enabled.
    now=datetime.now().replace(hour=12,minute=5)
    assert Q.check(s,now) is None and len(calls)==1
    assert Q.arm_channel(True,True)["ok"]
    # Manually reset fixture day to simulate a future scheduled slot.
    A.put_state(q_day="",q_sent=[])
    assert Q.check(A.load(),now) and len(calls)==2
    assert Q.check(A.load(),now) is None and len(calls)==2
    # Format routing is exact, all media have proper upload signatures.
    for fmt in ("gif","sticker","text"):
        s=A.put(q_format=fmt,q_target="test",q_gif_seconds=2,q_gif_fps=4)
        p=Q.preview(s,text="Тестове питання",genre="custom")
        assert p["ok"] and Q.send_preview(p["id"],True)["ok"]
        assert calls[-1][0:2]==(fmt,"@staging_test_channel")
        if fmt=="gif":assert calls[-1][2].startswith(b"GIF")
        if fmt=="sticker":assert calls[-1][2].startswith(b"RIFF") and "caption" not in calls[-1][3]
    s=A.put(q_format="photo",q_target="both")
    p=Q.preview(s);assert p["ok"]
    A.put(q_size="portrait")
    try:Q.send_preview(p["id"],True);raise AssertionError("stale preview")
    except ValueError:pass
    p=Q.preview(A.load(),text="Питання для обох",genre="custom")
    assert Q.send_preview(p["id"],True)["ok"] and calls[-2][1]==123 and calls[-1][1]=="@main_test_channel"

    # New page service: stale background writes cannot override newer controls,
    # and the public schedule permission cannot be changed through an ordinary patch.
    import questionstudio as QS
    A.put(q_target="main",q_channel_auto=True)
    assert QS.handle({"op":"patch","revision":2,"values":{"q_target":"chat","q_margin":12}})["ok"]
    assert not A.load()["q_channel_auto"]
    assert QS.handle({"op":"patch","revision":1,"values":{"q_margin":8}})["ok"]
    assert A.load()["q_margin"]==12
    assert not QS.handle({"op":"patch","revision":3,"values":{"q_channel_auto":True}})["ok"]
    assert not QS.handle({"op":"patch","revision":3,"values":{"q_accent":"bad"}})["ok"]
    s=A.put(q_style="random",q_format="photo")
    p=Q.preview(s,text="Стабільне питання",genre="custom")
    assert p["ok"] and p["style_key"] in D.STYLES and p["style_key"]!="random"
    p2=Q.preview(s,text=p["text"],genre=p["genre"],style_key=p["style_key"])
    assert p2["style_key"]==p["style_key"]
    QS._REVISIONS.clear()
    # Open the separate constructor and verify automatic, fixed, exact previews.
    A.put(q_target="main",q_format="photo",q_size="landscape",q_channel_auto=False,ui_motion=False,
          pin_hash="",start_page="questions",mode_follow=False)
    app=QApplication([])
    old=bridge.info
    bridge.info=lambda:dict(old(),setup=False,news=[],start="questions",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    backend=bridge.Bridge()
    engine=QQmlApplicationEngine()
    warnings=[]
    engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",backend)
    engine.addImportPath(str(native))
    engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(1300,840);win.show();win.requestActivate()
    other=QWindow();other.resize(220,160)
    def js(code):
        exp=QQmlExpression(engine.contextForObject(win),win,code)
        val,_=exp.evaluate()
        assert not exp.hasError(),exp.error().toString()
        return val
    def visual_find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            found=visual_find(child,name)
            if found:return found
        return None
    def until(condition):
        deadline=time.monotonic()+12
        while not condition():
            assert time.monotonic()<deadline,warnings
            app.processEvents();time.sleep(.01)
    try:
        until(lambda:js("pages.item && pages.item.vals && pages.item.current"))
        assert js("App.info.pages.some(p=>p.key==='questions')")
        assert js("pages.item.stats.total")==len(Q.QUESTIONS)
        assert js("pages.item.stats.genres")==14
        assert visual_find(win.contentItem(),"qLibraryStats").isVisible()
        initial_sends=js("pages.item.stats.sent_since_upgrade")
        before=len(calls)
        state_before=A.load_state()
        until(lambda:visual_find(win.contentItem(),"qPreviewImage").property("ready"))
        draft=visual_find(win.contentItem(),"qDraftText")
        fixed=visual_find(win.contentItem(),"qFixedPreview")
        scroll=visual_find(win.contentItem(),"qSettingsScroll")
        assert draft.property("text") and fixed.isVisible()
        loc=fixed.mapToScene(QPointF(0,0))
        scroll.setProperty("contentY",300);app.processEvents()
        assert fixed.mapToScene(QPointF(0,0))==loc
        first=js("pages.item.result.id")
        question=draft.property("text")
        js('pages.item.set("q_size","portrait")')
        assert not visual_find(win.contentItem(),"qSend").isEnabled()
        until(lambda:js("pages.item.current && pages.item.result.width===1080 && pages.item.result.height===1350"))
        assert js("pages.item.result.id")!=first and draft.property("text")==question
        first=js("pages.item.result.id")
        # Multiple fast changes must yield only the latest settings, even during rendering.
        js('pages.item.set("q_style","neon");pages.item.set("q_margin",12);pages.item.set("q_palette","custom");pages.item.set("q_accent","#F0AB12")')
        until(lambda:js("pages.item.current && pages.item.result.id !== "+repr(first)))
        assert A.load()["q_style"]=="neon" and A.load()["q_margin"]==12 and A.load()["q_accent"]=="#f0ab12"
        first=js("pages.item.result.id")
        draft.setProperty("text","Оновлене питання?")
        app.processEvents()
        assert not visual_find(win.contentItem(),"qSend").isEnabled()
        until(lambda:js("pages.item.current && pages.item.result.text==='Оновлене питання?'"))
        assert js("pages.item.result.id")!=first
        assert len(calls)==before and A.load_state()==state_before
        assert js("pages.item.stats.sent_since_upgrade")==initial_sends
        # The actual text control refreshes before Enter or focus loss, not just via host.set.
        js('pages.item.jumpToKey("q_title")')
        knob=visual_find(win.contentItem(),"qKnob_q_title")
        assert knob is not None
        def find_input(item):
            if item.metaObject().className().startswith("QQuickTextInput"):
                return item
            for child in item.childItems():
                found=find_input(child)
                if found:return found
            return None
        field=find_input(knob)
        assert field is not None
        field.forceActiveFocus()
        QTest.keyClick(win,Qt.Key_A,Qt.ControlModifier)
        for key in (Qt.Key_L,Qt.Key_I,Qt.Key_V,Qt.Key_E,Qt.Key_Space,Qt.Key_T,Qt.Key_I,Qt.Key_T,Qt.Key_L,Qt.Key_E):
            QTest.keyClick(win,key,Qt.ShiftModifier if key!=Qt.Key_Space else Qt.NoModifier)
        until(lambda:js("pages.item.current && pages.item.vals.q_title.toLowerCase()==='live title'"))
        assert field.hasActiveFocus() and A.load()["q_title"].lower()=="live title"
        assert len(calls)==before
        # Changing menu visibility must not remove the page from the default migrated order.
        assert "questions" in A.sanitize({"menu_order":["today","settings"]})["menu_order"]
        # Invalid partial color text blocks send while preserving the last valid color.
        js('pages.item.set("q_accent","#F")')
        assert not visual_find(win.contentItem(),"qSend").isEnabled()
        js('pages.item.set("q_accent","#123456")')
        until(lambda:js("pages.item.current"))
        assert A.load()["q_accent"]=="#123456"
        # Real animated preview, exact sticker/text formats and stable draft through changes.
        js('pages.item.set("q_format","gif");pages.item.set("q_gif_seconds",2);pages.item.set("q_gif_fps",4)')
        until(lambda:js("pages.item.current && pages.item.result.format === 'gif'"))
        until(lambda:visual_find(win.contentItem(),"qPreviewGif").property("ready"))
        gif=visual_find(win.contentItem(),"qPreviewGif")
        until(lambda:not gif.property("paused"))
        other.show();other.requestActivate()
        until(lambda:js("!App.visualActive && App.foreground") and gif.property("paused"))
        frame=gif.property("currentFrame")
        # Real undo timers and saving are not suspended with decorative motion.
        js('undo.offer({id:"test",text:"Test",sec:.6})')
        until(lambda:not js("!!undo.u"))
        assert gif.property("currentFrame")==frame and js("pages.item.current")
        win.requestActivate()
        until(lambda:js("App.visualActive") and not gif.property("paused"))
        other.hide()
        until(lambda:gif.property("currentFrame")!=frame)
        assert js("pages.item.result.text")== "Оновлене питання?"
        js('pages.item.set("q_format","sticker")')
        until(lambda:js("pages.item.current && pages.item.result.format === 'sticker'"))
        until(lambda:visual_find(win.contentItem(),"qPreviewImage").property("ready"))
        assert js("pages.item.result.width===512 && pages.item.result.height===512")
        js('pages.item.set("q_format","text")')
        until(lambda:js("pages.item.current && pages.item.result.format === 'text'"))
        assert len(calls)==before
        js('pages.item.set("q_format","photo");pages.item.set("q_size","landscape")')
        until(lambda:js("pages.item.current && pages.item.result.format === 'photo'"))
        until(lambda:visual_find(win.contentItem(),"qPreviewImage").property("ready"))
        # Real confirmation UI: cancel does not send; confirm sends current cached media once.
        def click(name):
            b=visual_find(win.contentItem(),name)
            assert b and b.isEnabled() and b.isVisible(),name
            QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,b.mapToScene(QPointF(b.width()/2,b.height()/2)).toPoint())
            app.processEvents()
        click("qSend");click("qCancelSend")
        assert len(calls)==before
        click("qSend")
        token=js("pages.item.result.id")
        exact=Q.PREVIEWS[token]["render"]["data"]
        click("qConfirmSend")
        until(lambda:len(calls)==before+1)
        assert calls[-1][2]==exact
        until(lambda:js("pages.item.current"))
        assert js("pages.item.stats.sent_since_upgrade")==initial_sends+1
        # New tab and reopen even if last edit had not reached disk.
        js('pages.item.set("q_margin",11);App.go("settings")')
        until(lambda:js("!App.questionBusy"))
        assert A.load()["q_margin"]==11
        js('App.go("questions")')
        until(lambda:js("pages.item.current && pages.item.vals.q_margin===11"))
        assert len(calls)==before+1
        # Fixed preview and send remain on screen at minimum window size.
        win.resize(980,640);app.processEvents()
        fixed=visual_find(win.contentItem(),"qFixedPreview")
        send=visual_find(win.contentItem(),"qSend")
        point=send.mapToScene(QPointF(0,send.height()))
        assert point.y()<=win.height() and point.x()>=0
        if os.environ.get("MLF_QUESTION_SCREENSHOT"):
            win.grabWindow().save(os.environ["MLF_QUESTION_SCREENSHOT"])
        # Top navigation reduces body height; sticky preview still fits.
        A.put(look="orbit")
        backend.relook();app.processEvents()
        until(lambda:js("Theme.nav === 'top'"))
        send=visual_find(win.contentItem(),"qSend")
        assert send.mapToScene(QPointF(0,send.height())).y() <= win.height()
        assert not warnings,warnings
        print("OK: 8,347 unique questions, legacy rotation, 14 genres, 18 styles, 12 palettes, 5 layouts, 5 animations, exact delivery and live stats.")
    finally:
        other.close();other.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-questions-") as tmp:
        run(Path(tmp))
