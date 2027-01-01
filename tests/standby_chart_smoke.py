"""No chart overflow while standby is opening, changing statistics or resizing."""
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PySide6.QtCore import QCoreApplication,QEvent,QUrl,QPointF
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickItem,QQuickWindow
from PySide6.QtWidgets import QApplication


def run(folder):
    src=Path(__file__).resolve().parents[1]/"src"
    native=src/"native";sys.path[:0]=[str(native),str(src)]
    os.environ["MLF_ACCOUNT_DIR"]=str(folder)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=folder,folder/"queue",folder/"done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings
    import bridge
    import standbystudio
    standbystudio.handle=lambda _:{"ok":False}
    app=QApplication([])
    appsettings.put(start_page="standby",look="pulse",ui_motion=True,lite_mode=False,pin_hash="",mode_follow=False)
    original=bridge.info;bridge.info=lambda:dict(original(),setup=False,news=[],start="standby",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    backend=bridge.Bridge()
    engine=QQmlApplicationEngine()
    warnings=[]
    engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",backend)
    engine.addImportPath(str(native));engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(980,640);win.show()
    def js(code):
        exp=QQmlExpression(engine.contextForObject(win),win,code)
        val,_=exp.evaluate();assert not exp.hasError(),exp.error().toString()
        return val
    def visual(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            r=visual(child,name)
            if r:return r
        return None
    def find(name):return visual(win.contentItem(),name)
    def wait(fn):
        end=time.monotonic()+10
        while not fn():
            assert time.monotonic()<end,warnings
            app.processEvents();time.sleep(.01)
    def state(values):
        data={"ok":True,"now":int(time.time()*1000),"status":{"k":"ok","t":"Працює","tip":""},
              "h":{"has_views":False,"periods":{k:[55,[1]*7] for k in ("7","30","365")},
                   "parts":[{"name":n,"pct":v,"n":c,"avg":None} for n,v,c in zip(("Ранок","День","Вечір","Ніч"),values,(25,0,27,3))],
                   "month":{"n":55,"prev":20,"d":10},"year":{"n":55,"prev":20,"d":10},"first":"01.01.2026"},
              "area":{"title":"Підписники","value":415,"pts":[400,415],"d":3,"diff":15,"tip":"Тест","days":["01.01","02.01"]},
              "tg":0,"queue":0,"no_time":0,"total":55,"today":0,"today_all":1,"week_days":0,
              "next":None,"wave":standbystudio._calm(),"last":0,"ready":0,"all":0,"up":[]}
        js("pages.item.take("+json.dumps(data)+")")
    def bounds(seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            app.processEvents()
            bars=find("standbyChartBars")
            for i in range(4):
                b=find("standbyChartBar_"+str(i))
                if b and bars:
                    pos=b.mapToItem(bars,QPointF(0,0))
                    assert math.isfinite(b.height()) and b.height()<=bars.height()+1 and pos.y()>=-1,(i,b.height(),bars.height(),pos.y())
            time.sleep(.007)
    try:
        wait(lambda:js("App.page === 'standby' && pages.item"))
        state([45.5,0,49.1,5.5])
        wait(lambda:find("standbyChartBar_3"))
        bounds(.7)
        state([0,100,0,0]);bounds(.09);win.resize(1350,840);bounds(.1);win.resize(980,640)
        state([45.5,0,49.1,5.5]);bounds(.7)
        a,b,c,d=[find("standbyChartBar_"+str(i)).height() for i in range(4)]
        assert c>a>d>b, (a,b,c,d)
        if os.environ.get("MLF_CHART_SCREENSHOT"):
            win.grabWindow().save(os.environ["MLF_CHART_SCREENSHOT"])
        assert not warnings,warnings
        print("OK: chart ratios bounded throughout opening/data changes/resizes.")
    finally:
        backend._pool.waitForDone(4000);engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-chart-") as tmp:run(Path(tmp))
