"""Exercise device selection policy and real native Player without real media/hardware.

Hot-plug fixtures are synthetic; actual Windows audio devices require a PC test.
"""
import json, os, sys, tempfile, time, wave
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
SRC = Path(__file__).resolve().parents[1] / "src"
sys.path[:0] = [str(SRC / "native"), str(SRC)]
from PySide6.QtCore import QCoreApplication, QEvent, QUrl, QObject, Property, QByteArray
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent, QQmlExpression
from PySide6.QtQuick import QQuickWindow, QQuickItem
from PySide6.QtWidgets import QApplication

class ByteFixture(QObject):
    @Property(QByteArray, constant=True)
    def a(self): return QByteArray(b"\x00\x10\xff")
    @Property(QByteArray, constant=True)
    def b(self): return QByteArray(b"\x00\x10\xfe")

def run(root):
    os.environ["MLF_ACCOUNT_DIR"] = str(root)
    import poster
    poster.BASE, poster.QUEUE, poster.DONE = root, root/"queue", root/"done"
    poster.QUEUE.mkdir(); poster.DONE.mkdir()
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A, bridge, playerstudio
    A.SETTINGS_FILE=root/"settings.json"; A.STATE_FILE=root/"state.json"
    A.put(start_page="player", mode="dark", mode_follow=False, pin_hash="", seen_changes="9999")
    bridge.PREFS=root/"native_ui.json"; bridge.PLAY=root/"play"
    old=bridge.info
    bridge.info=lambda:dict(old(), setup=False, news=[], start="player", memory=False, upd=None)
    bridge.rail=lambda:{"ok":False}
    playerstudio.state=lambda src:{"ok":True,"src":src,"items":[],"cut":0}
    app=QApplication([])
    br=bridge.Bridge(); engine=QQmlApplicationEngine(); warns=[]
    engine.rootContext().setContextProperty("backend",br)
    fixture=ByteFixture()
    engine.rootContext().setContextProperty("fixture",fixture)
    engine.addImportPath(str(SRC/"native"))
    # Run the exact production JS within Qt's JS engine, including QByteArray conversion.
    c=QQmlComponent(engine)
    c.setData('''import QtQuick
import "audioRouting.js" as Routing
QtObject {
    function check() {
        const s={id:fixture.a, description:"Same",isDefault:true}
        const h={id:fixture.b, description:"Same",isDefault:false}
        const a=Routing.key(s), b=Routing.key(h)
        if(!a || !b || a===b) return "ID collision: "+a+" "+b
        if(Routing.key({id:"unicode-\xc3\xa9"})===Routing.key({id:"unicode"}))return "string ID collision"
        let r=Routing.resolve([s,h],s,"")
        if(r.device!==s || r.rows.length!==3 || r.missing)return "initial default"
        r=Routing.resolve([s,h],h,"")
        if(r.device!==h || r.missing)return "default changed"
        r=Routing.resolve([h,s],h,a)
        if(r.device!==s || r.missing)return "explicit, reordered"
        r=Routing.resolve([s],s,b)
        if(r.device!==s || !r.missing)return "unplug fallback"
        r=Routing.resolve([h,s],s,b)
        if(r.device!==h || r.missing)return "reconnect"
        r=Routing.resolve([], {id:"",description:""},b)
        if(r.rows.length!==1 || !r.missing || r.name!=="Немає пристроїв")return "no devices"
        return "OK"
    }
}'''.encode('utf-8'),QUrl.fromLocalFile(str(SRC/"native"/"RouteTest.qml")))
    assert c.isReady(),c.errorString()
    ob=c.create(); e=QQmlExpression(engine.contextForObject(ob),ob,"check()"); result,_=e.evaluate()
    assert not e.hasError() and result=="OK",(result,e.error().toString())
    ob.deleteLater()
    engine.warnings.connect(lambda rs:warns.extend(x.toString() for x in rs))
    engine.load(QUrl.fromLocalFile(str(SRC/"native/Main.qml")))
    assert engine.rootObjects(),warns
    win=engine.rootObjects()[0];win.resize(1360,800);win.show();win.requestActivate()
    def js(code):
        ex=QQmlExpression(engine.contextForObject(win),win,code);v,_=ex.evaluate()
        assert not ex.hasError(),ex.error().toString()
        return v
    def until(fn,sec=10):
        end=time.monotonic()+sec
        while not fn():
            assert time.monotonic()<end,warns
            app.processEvents();time.sleep(.01)
    def find(item,name):
        if item.objectName()==name:return item
        for x in item.childItems():
            o=find(x,name)
            if o:return o
    try:
        until(lambda:js("App.page==='player' && pages.item && pages.item.loaded"))
        menu=find(win.contentItem(),"playerAudioOutput");assert menu
        assert js("App.audioRoute.rows.length>=1 && App.audioPreference===''")
        # No audio hardware is necessary for a real decoded silent local WAV.
        wav=root/"test.wav"
        with wave.open(str(wav),"wb") as f:
            f.setparams((1,2,8000,0,"NONE","not compressed"));f.writeframes(b"\0\0"*8000*9)
        track={"p":str(wav),"u":QUrl.fromLocalFile(str(wav)).toString(),"t":"Test","a":"Test","d":9,"c":"","s":"","k":"music","n":1}
        js("App.playList("+json.dumps([track])+",0,'routing')")
        until(lambda:js("App.deck && App.deck.playing && App.deck.pos>.1"))
        # Simulate saved unavailable preference; actual system fallback remains bound.
        js("App.audioPreference='s:disconnected-fixture'; App.setPref('audio_output',App.audioPreference)")
        assert js("App.audioRoute.missing")
        assert menu.property("text").startswith("Тимчасово")
        at=js("App.deck.at");pos=js("App.deck.pos");serial=js("App.deck.prepareSeq")
        expr=QQmlExpression(engine.contextForObject(menu),menu,"choose('')");expr.evaluate();assert not expr.hasError()
        until(lambda:js("App.audioPreference==='' && !App.audioRoute.missing && App.deck.playing"))
        assert js("App.deck.at")==at and js("App.deck.prepareSeq")==serial
        assert js("App.deck.pos")>=pos-.1
        assert json.loads(br.pref("audio_output"))==""
        assert not js("App.audioRoute.missing")
        # A stale menu choice after unplug is ignored.
        js("App.setAudioOutput('s:not-present')")
        assert js("App.audioPreference===''")
        js("App.deck.pause()");until(lambda:not js("App.deck.playing"))
        js("App.audioPreference='s:disconnected-fixture'; App.setAudioOutput('')")
        assert not js("App.deck.playing") and js("App.deck.at")==at
        # Navigate away and back; output setting and current track are not recreated.
        js("App.go('notes')");until(lambda:js("App.page==='notes'"))
        js("App.go('player')");until(lambda:find(win.contentItem(),"playerAudioOutput"))
        assert js("App.audioPreference==='' && App.deck.prepareSeq===%d"%serial)
        assert not warns,warns
        print("OK: real Qt byte IDs, system default, duplicate names, manual route, unplug/reconnect, empty list, Player menu, preference, paused and playing track preserved.")
    finally:
        br._media_pool.waitForDone(4000);br._pool.waitForDone(4000)
        engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-output-") as tmp:run(Path(tmp))
