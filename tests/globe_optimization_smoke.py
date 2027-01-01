"""Standby interaction regression: actual Qt page, bounded rendering/city pool,
zoom hysteresis, coalesced camera projection and adaptive latency at any zoom.
Software scene graph tests QML/control behavior; GLSL gets its own EGL test.
"""
import os,sys,tempfile,time,math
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
    import appsettings as A,bridge,standbystudio
    standbystudio.handle=lambda _:{"ok":False}
    A.put(start_page="standby",look="clay",ui_motion=True,lite_mode=False,pin_hash="",mode_follow=False,auto_mode=False,performance_profile="balanced")
    original=bridge.info;bridge.info=lambda:dict(original(),setup=False,news=[],start="standby",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    app=QApplication([]);backend=bridge.Bridge();engine=QQmlApplicationEngine()
    warnings=[];engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",backend)
    engine.addImportPath(str(native));engine.load(QUrl.fromLocalFile(str(native/"Main.qml")))
    win=engine.rootObjects()[0];win.resize(1600,960);win.show();win.requestActivate()
    def find(item,name):
        if item.objectName()==name:return item
        for x in item.childItems():
            r=find(x,name)
            if r:return r
    def settle(sec=.1):
        end=time.monotonic()+sec
        while time.monotonic()<end:app.processEvents();time.sleep(.005)
    def until(pred,timeout=8):
        end=time.monotonic()+timeout
        while not pred():
            assert time.monotonic()<end,warnings
            settle(.025)
    def js(item,code):
        e=QQmlExpression(engine.contextForObject(item),item,code);v,_=e.evaluate()
        assert not e.hasError(),e.error().toString()
        return v
    try:
        until(lambda:find(win.contentItem(),"standbyGlobe"))
        g=find(win.contentItem(),"standbyGlobe");fx=find(g,"planetShader")
        assert .45<g.property("renderScale")<=.72
        assert g.property("renderWidth")*g.property("renderHeight")<900000
        assert fx.property("uQuality")==g.property("shaderQuality")
        until(lambda:g.property("visualRunning"))
        # The planet clock should advance less frequently than the crown clock.
        changes=0;before=g.property("planetTime");t0=g.property("t");end=time.monotonic()+.85
        while time.monotonic()<end:
            settle(.02);now=g.property("planetTime")
            if now!=before:changes+=1;before=now
        assert 1<=changes<=5 and g.property("t")>t0,(changes,t0,g.property("t"))
        js(g,"look(31.3,48.55,8)")
        until(lambda:abs(g.property("zoom")-8)<.01)
        until(lambda:g.property("regionLoaded") and fx.property("uDet")>.9)
        until(lambda:not g.property("visualRunning"))
        deep_clock=g.property("planetTime");settle(.20);assert g.property("planetTime")==deep_clock
        until(lambda:find(g,"globeCityOverlay"))
        c=find(g,"globeCityOverlay")
        until(lambda:c.property("renderedCount")>0 and c.property("allocatedCount")>=c.property("renderedCount"))
        assert c.property("allocatedCount")<=c.property("poolLimit")<js(c,"all.length")
        assert js(c,"spots.some(s=>s.d[0]==='Київ')"),js(c,"spots.map(s=>s.d[0])")
        # All camera changes in one turn must be coalesced into one projection.
        settle(.2);before=c.property("projectionCount")
        for i in range(70):
            g.setProperty("lon",31.3+i*.002);g.setProperty("lat",48.55+i*.001)
        assert c.property("projectionCount")==before
        settle(.15)
        assert 0<c.property("projectionCount")-before<=2
        # Simulated slow frame observations work at deep zoom and do not wait
        # for 60 frames; adequate samples have slow recovery, not oscillation.
        js(g,"qualityStep=0; slowSamples=0; fastSamples=0; qualityChangedAt=0")
        initial=g.property("renderScale")
        js(g,"observeLatency(300,40,10000);observeLatency(200,40,10001)")
        assert g.property("qualityStep")==1 and g.property("renderScale")<initial
        js(g,"observeLatency(320,40,12000);observeLatency(200,40,12001)")
        assert g.property("qualityStep")==2 and fx.property("uQuality")<=.55
        # Quantized resolution remains bounded at every profile.
        for p,budget in (("eco",430000),("balanced",900000),("high",1900000)):
            A.put(performance_profile=p);backend.relook();settle()
            assert g.property("renderWidth")*g.property("renderHeight")<=budget
        # Zooming out and immediately back in retains regional textures.
        g.setProperty("lz",0.);settle(.15);assert g.property("regionLoaded")
        g.setProperty("lz",math.log(3));settle(.15);assert g.property("regionLoaded")
        g.setProperty("lz",0.);until(lambda:not g.property("regionLoaded"),3)
        assert not warnings,warnings
        print("OK: bounded framebuffer at all profiles; independent planet cadence; adaptive quality while zoomed; pooled cities/Kyiv, coalesced projection; regional texture hysteresis.")
    finally:
        backend._pool.waitForDone(4000);engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-globe-opt-") as t:run(Path(t))
