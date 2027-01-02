"""Real native fullscreen Player, same Deck, synthetic audio/text only."""
import json, os, sys, tempfile, time, wave, math, struct
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.update(QT_QUICK_BACKEND="software")
SRC=Path(__file__).resolve().parents[1]/"src"
sys.path[:0]=[str(SRC/"native"),str(SRC)]
from PySide6.QtCore import QCoreApplication,QEvent,QUrl,Qt,QObject
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtGui import QWindow
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PIL import Image,ImageDraw

def run(root):
    os.environ["MLF_ACCOUNT_DIR"]=str(root)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=root,root/"queue",root/"done"
    poster.QUEUE.mkdir();poster.DONE.mkdir()
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A,bridge,playerstudio,lyrics,standbystudio
    A.SETTINGS_FILE=root/"settings.json";A.STATE_FILE=root/"state.json"
    A.put(start_page="player",look="pulse",mode="dark",mode_follow=False,auto_mode=False,ui_motion=True,lite_mode=False,pin_hash="",seen_changes="9999")
    bridge.PREFS=root/"native_ui.json";bridge.PLAY=root/"play"
    old=bridge.info
    bridge.info=lambda:dict(old(),setup=False,news=[],start="player",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    standbystudio.handle=lambda _ : {"ok":False}
    rows=[];response_calls=[];cover_calls=[];ly_calls=[]
    art=root/"art.png"
    im=Image.new("RGB",(512,512),"#17182e");draw=ImageDraw.Draw(im)
    for i in range(220,0,-3):draw.ellipse((256-i,256-i,256+i,256+i),outline=(55+i//2,35+i//3,100+i//2),width=2)
    im.save(art)
    arturl=QUrl.fromLocalFile(str(art)).toString()
    path=root/"silent.wav"
    # An original test tone, not a piece of music.
    frames=bytearray()
    for i in range(8000):frames.extend(struct.pack("<h",int(12000*math.sin(2*math.pi*137*i/8000))))
    with wave.open(str(path),"wb") as out:
        out.setparams((1,2,8000,0,"NONE","not compressed"));out.writeframes(bytes(frames)*45)
    for i in range(120):
        rows.append({"p":str(path)+f"/{i}","u":QUrl.fromLocalFile(str(path)).toString()+"?track="+str(i),
                     "t":f"Нічне місто · {i+1:02d}","a":"Music L.F. • Demo","d":45,"c":arturl if i==0 else "","s":"Локальна папка","k":"music","n":1,"e8":False,"m":False})
    # real URL for the playing first track; other rows are harmless list fixtures.
    rows[0]["u"]=QUrl.fromLocalFile(str(path)).toString()
    def state(src):
        response_calls.append(src);return {"ok":True,"src":src,"items":rows,"cut":0}
    def covers(paths):
        cover_calls.append(list(paths));return {"ok":True,"covers":{x:arturl for x in paths},"pending":[]}
    playerstudio.state=state;playerstudio.covers=covers
    def lyric_handle(d):
        ly_calls.append(d["p"])
        return {"ok":True,"st":"text","p":d["p"],"sync":True,"own":True,"shift":0,
                "a":"Demo","t":"Нічне місто","ask":"Demo","list":[],"lines":[[0,"Тиша за вікном"],[2,"Місто дихає світлом"],[5,"Ми слухаємо ніч"],[8,"Ще один крок до світанку"],[12,"Поряд тільки небо"],[17,"Вогні на горизонті"],[21,"Новий день"]] }
    lyrics.handle=lyric_handle
    app=QApplication([]);br=bridge.Bridge()
    engine=QQmlApplicationEngine();warnings=[]; phase=["startup"]
    def warning(rs):
        warnings.extend(x.toString() for x in rs);print("WARNING PHASE",phase[0],[x.toString() for x in rs],flush=True)
    engine.warnings.connect(warning)
    engine.rootContext().setContextProperty("backend",br)
    engine.addImportPath(str(SRC/"native"))
    engine.load(QUrl.fromLocalFile(str(SRC/"native/Main.qml")));assert engine.rootObjects(),warnings
    win=engine.rootObjects()[0];win.resize(1360,800);win.show();win.requestActivate()
    def js(code):
        e=QQmlExpression(engine.contextForObject(win),win,code);v,_=e.evaluate()
        assert not e.hasError(),e.error().toString()
        return v
    def until(fn,seconds=10):
        stop=time.monotonic()+seconds
        while not fn():
            assert time.monotonic()<stop,warnings
            app.processEvents();time.sleep(.01)
    def settle(n=.2):
        end=time.monotonic()+n
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
    def find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            a=find(child,name)
            if a:return a
    def focus():return find(win.contentItem(),"playerFocusView")
    def click(item):
        p=item.mapToScene(item.boundingRect().center()).toPoint()
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,p);app.processEvents()
    def shot(name):
        if os.environ.get("MLF_FOCUS_SHOTS"):
            dest=Path(os.environ["MLF_FOCUS_SHOTS"]);dest.mkdir(parents=True,exist_ok=True)
            settle(.3)
            assert win.grabWindow().save(str(dest/(name+".png")))
    def assert_full():
        assert js("App.playerFocus && root.visibility===Window.FullScreen && pages.item!==null")
        assert js("pages.x===0 && pages.y===0")
        assert not find(win.contentItem(),"mainRail").property("active")
        assert not find(win.contentItem(),"mainTopNav").property("active")
        assert focus() and find(focus(),"focusTransport").isVisible()
    try:
        until(lambda:js("App.page==='player' && pages.item.loaded && App.visualActive"))
        # Empty-player entry: user can select a song even before playing.
        regular=find(win.contentItem(),"playerTrackList")
        until(lambda:regular.property("contentHeight")>2000)
        settle(.3)
        regular.setProperty("contentY",1620.)
        settle(.2); normal_scroll=regular.property("contentY"); assert normal_scroll>500,(normal_scroll,regular.property("contentHeight"))
        phase[0]="entry"; click(find(win.contentItem(),"playerFullscreenButton"))
        until(lambda:focus() is not None)
        assert_full()
        js("App.setPlayerFocusLayout('list')")
        until(lambda:find(focus(),"focusTrackList") is not None)
        # Use the actual focus list to begin playing from the original source.
        js("pages.item.play(0)")
        until(lambda:js("App.deck && App.deck.playing && App.deck.pos>.12"))
        seq=js("App.deck.prepareSeq")
        current=js("App.deck.track.u")
        assert len(response_calls)==1,response_calls
        # All layouts use the same track and do not rerun list loading.
        for mode in ("lyrics","split","cover","list"):
            phase[0]="layout "+mode; js("App.setPlayerFocusLayout("+repr(mode)+")")
            until(lambda:js("App.playerFocusLayout==="+repr(mode)))
            settle(.35)
            assert_full()
            assert js("App.deck.prepareSeq") == seq and js("App.deck.track.u")==current
            assert js("App.deck.playing")
            assert bool(find(focus(),"focusLyrics")) == (mode in ("lyrics","split"))
            assert bool(find(focus(),"focusTrackList")) == (mode in ("list","split"))
            assert find(focus(),"focusCoverLoader").property("active") == (mode=="cover")
            assert js("App.deck.waveVisible") == (mode=="cover")
            if mode=="lyrics":
                ly=find(focus(),"focusLyrics")
                until(lambda:ly.property("st")=="text")
                # Long ordinary line: no fixed 20-Hz timer between player reports.
                tick=ly.findChild(QObject,"lyricsSyncTimer")
                assert tick is not None and not tick.property("repeat")
                js("App.deck.seek(.25)")
                until(lambda:ly.property("at")==3)
                assert not tick.property("running"),(ly.property("now"),ly.property("at"))
                # Pause, backward seek, resume: correct line without a timer.
                js("App.deck.pause();App.deck.seek(.025)")
                until(lambda:ly.property("at")==0)
                assert not tick.property("running")
                js("App.deck.play()")
                until(lambda:ly.property("at")==1)
            shot(mode)
        assert len(response_calls)==1,response_calls
        # Theme changes, even on a top-navigation and clay theme, keep the
        # focus surface and deck intact.
        for look,mode in (("orbit","light"),("clay","light"),("brut","dark"),("pulse","dark")):
            phase[0]="theme "+look; A.put(look=look,mode=mode);br.relook();settle(.2)
            assert_full()
            assert js("App.deck.prepareSeq")==seq
        assert max(map(len,cover_calls),default=0)<=32
        # A seek, pause and keyboard hotkeys work; no rebuild of playback.
        phase[0]="play controls"; seek=find(focus(),"focusSeek")
        e=QQmlExpression(engine.contextForObject(seek),seek,"done(.35)");e.evaluate();assert not e.hasError()
        until(lambda:js("App.deck.pos>14"))
        click(find(focus(),"focusPlay"));until(lambda:not js("App.deck.playing"))
        click(find(focus(),"focusPlay"));until(lambda:js("App.deck.playing"))
        assert js("App.deck.prepareSeq")==seq
        js("App.setPlayerFocusLayout('cover')")
        until(lambda:js("App.deck.waveRunning"))
        # Focus/visual optimization remains effective while another window active.
        phase[0]="focus loss"; other=QWindow();other.resize(250,140);other.show();other.requestActivate()
        until(lambda:not js("App.visualActive"))
        assert not js("App.deck.waveRunning") and js("App.deck.playing")
        other.close();win.requestActivate()
        until(lambda:js("App.visualActive"))
        # ESC restores normal geometry and persisted layout.
        phase[0]="escape"; QTest.keyClick(win,Qt.Key_Escape)
        until(lambda:not js("App.playerFocus"))
        assert js("root.visibility===Window.Windowed && App.deck.prepareSeq===%d"%seq)
        settle(.3)
        assert abs(find(win.contentItem(),"playerTrackList").property("contentY")-normal_scroll)<60
        assert find(win.contentItem(),"mainRail").property("active") or find(win.contentItem(),"mainTopNav").property("active")
        # Ordinary reader hides the actual list model, restores its prior scroll.
        phase[0]="normal lyrics hidden list"
        js("pages.item.toggleWords()")
        until(lambda:find(win.contentItem(),"normalLyrics") is not None)
        assert not js("pages.item.normalListVisible")
        assert find(win.contentItem(),"playerTrackList").property("count")==0
        js("pages.item.big=true")
        until(lambda:not js("App.deck.waveRunning"))
        js("pages.item.big=false;pages.item.toggleWords()")
        until(lambda:js("pages.item.normalListVisible"))
        settle(.2)
        assert find(win.contentItem(),"playerTrackList").property("count")==120
        assert abs(find(win.contentItem(),"playerTrackList").property("contentY")-normal_scroll)<60
        assert json.loads(br.pref("pl_focus_layout"))=="cover"
        # Maximize, F11, F11 returns to the same maximized state.
        phase[0]="maximize"; win.showMaximized();settle()
        QTest.keyClick(win,Qt.Key_F11);until(lambda:js("App.playerFocus"))
        assert_full()
        QTest.keyClick(win,Qt.Key_F11);until(lambda:not js("App.playerFocus"))
        assert js("root.visibility===Window.Maximized")
        # Exiting via navigation or the tray restores normal navigation.
        js("root.enterFullscreen(true)");until(lambda:focus() is not None)
        phase[0]="navigate away"; js("App.go('notes')");until(lambda:js("!App.playerFocus && App.page==='notes'"))
        assert js("root.visibility===Window.Maximized")
        until(lambda:js("pages.item!==null && pages.status===Loader.Ready"));settle(.5)
        phase[0]="navigate back"; js("App.go('player')");until(lambda:js("pages.item && pages.item.loaded"))
        js("root.enterFullscreen(true)");until(lambda:focus() is not None)
        phase[0]="tray hide"; win.hide();br.set_shown(False)
        win.setWindowState(Qt.WindowState.WindowMaximized);settle()
        assert not js("App.playerFocus")
        phase[0]="tray open"; br.set_shown(True);win.showMaximized();win.requestActivate();until(lambda:js("pages.item && pages.item.loaded"))
        assert js("App.deck.playing && App.deck.prepareSeq===%d"%seq)
        assert not warnings,warnings
        print("OK: real focus entry, four layouts, no bars, same deck/list, bounded covers, lyrics, seek/pause, wave/focus, F11/Esc, maximized/tray restore.")
    finally:
        if js("!!App.deck"):js("App.deck.close()")
        win.hide();br.set_shown(False);settle(.25)
        br._media_pool.waitForDone(4000);br._pool.waitForDone(4000)
        br.savePrefs();settle(.2)
        win.releaseResources()
        engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        app.processEvents()

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-focus-") as td:run(Path(td))
