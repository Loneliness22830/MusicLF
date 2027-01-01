"""Verify actual standby page's theme bindings while changing style and mode."""
import os, sys, tempfile, time
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PySide6.QtCore import QCoreApplication,QEvent,QUrl
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickItem,QQuickWindow
from PySide6.QtWidgets import QApplication

def run(folder):
    src=Path(__file__).resolve().parents[1]/"src";native=src/"native"
    sys.path[:0]=[str(native),str(src)]
    os.environ["MLF_ACCOUNT_DIR"]=str(folder)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=folder,folder/"queue",folder/"done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A, bridge, standbystudio, looks
    standbystudio.handle=lambda _:{ "ok":False }
    A.put(start_page="standby",look="brut",ui_motion=False,lite_mode=False,pin_hash="",mode_follow=False,auto_mode=False)
    original=bridge.info;bridge.info=lambda:dict(original(),setup=False,news=[],start="standby",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    app=QApplication([]);backend=bridge.Bridge();engine=QQmlApplicationEngine()
    warnings=[];engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",backend)
    engine.addImportPath(str(native));engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(1100,720);win.show()
    def find(item,name):
        if item.objectName()==name:return item
        for x in item.childItems():
            r=find(x,name)
            if r:return r
    def settle(sec=.10):
        end=time.monotonic()+sec
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
    try:
        end=time.monotonic()+10
        while not (g:=find(win.contentItem(),"standbyGlobe")):
            assert time.monotonic()<end,warnings
            settle()
        shader=find(g,"planetShader");fallback=find(g,"planetFallback")
        assert shader and fallback and fallback.isVisible()
        for key in looks.LOOKS:
            for dark in (True,False):
                A.put(look=key,mode="dark" if dark else "light")
                backend.relook();settle()
                t=looks.tokens(key,dark)
                for q,c in (("uGa","ga"),("uGm","gm"),("uGb","gb"),("uBg","nbg")):
                    assert shader.property(q).name()==t[c],(key,dark,q,shader.property(q).name(),t[c])
                assert abs(shader.property("uGrade")-t["gk"])<1e-5
                assert shader.property("uMode")== (2. if key=="neon" else t["globe"])
                assert fallback.isVisible()
                g.setProperty("day",not g.property("day"));settle(.04)
                assert shader.property("uDay")==float(g.property("day"))
        g.setProperty("flatMap",True);settle(.1)
        assert shader.property("uFlat")==1.
        g.setProperty("flatMap",False);settle(.1)
        assert shader.property("uFlat")==0.
        assert not warnings,warnings
        print("OK: real standby page, 12 styles × light/dark, day/night, 2D/3D, software fallback; no QML warnings")
    finally:
        backend._pool.waitForDone(4000);engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-globe-") as t:run(Path(t))
