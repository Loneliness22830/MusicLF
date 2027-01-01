"""Daily question templates, exact preview sending, no accidental public schedule; no live Telegram."""
import io
import os
import sys
import tempfile
import time
from datetime import datetime,timedelta
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PIL import Image
from PySide6.QtCore import QCoreApplication,QEvent,QUrl,QPointF,Qt
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickItem, QQuickWindow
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

    # Open real settings section and generate an editable preview locally.
    A.put(q_target="main",q_format="photo",q_size="landscape",q_channel_auto=False,ui_motion=False,
          pin_hash="",start_page="settings",mode_follow=False)
    app=QApplication([])
    old=bridge.info
    bridge.info=lambda:dict(old(),setup=False,news=[],start="settings",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    backend=bridge.Bridge()
    engine=QQmlApplicationEngine()
    warnings=[]
    engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",backend)
    engine.addImportPath(str(native))
    engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(1300,840);win.show()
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
        until(lambda:js("pages.item && pages.item.live && !!pages.item.live.looks"))
        js('pages.item.open("content")')
        js('pages.item.jump(pages.item.rows.find(r=>r.card==="qnow"&&!r.field))')
        until(lambda:visual_find(win.contentItem(),"qPreview"))
        before=len(calls)
        button=visual_find(win.contentItem(),"qPreview")
        assert button.isEnabled() and button.isVisible()
        point=button.mapToScene(QPointF(button.width()/2,button.height()/2)).toPoint()
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,point)
        until(lambda:js("pages.item.got.q && pages.item.got.q.ok"))
        assert len(calls)==before
        until(lambda:visual_find(win.contentItem(),"qDraftText"))
        assert visual_find(win.contentItem(),"qDraftText").property("text")
        until(lambda:visual_find(win.contentItem(),"qPreviewImage").property("ready"))
        app.processEvents()
        if os.environ.get("MLF_QUESTION_SCREENSHOT"):
            win.grabWindow().save(os.environ["MLF_QUESTION_SCREENSHOT"])
        draft=visual_find(win.contentItem(),"qDraftText")
        draft.setProperty("text","Оновлене питання?")
        app.processEvents()
        assert not visual_find(win.contentItem(),"qSend").isEnabled()
        # Animated GIF is previewable in the real Qt settings component, not just generated on disk.
        js('pages.item.set("q_format","gif")')
        until(lambda:js("pages.item.pendingWrites === 0"))
        js('pages.item.run("q_sample",{fresh:false,text:"Чи є у тебе улюблена пісня?",genre:"music"},(r,h)=>h.keep("q",r))')
        until(lambda:js("pages.item.got.q && pages.item.got.q.format === 'gif'"))
        until(lambda:visual_find(win.contentItem(),"qPreviewGif").property("ready"))
        assert len(calls)==before
        assert not warnings,warnings
        print("OK: 5 templates, sizes, animated GIF, 512 transparent WebP, private/channel/both, explicit schedule & exact preview, Qt settings.")
    finally:
        backend._pool.waitForDone(4000)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-questions-") as tmp:
        run(Path(tmp))
