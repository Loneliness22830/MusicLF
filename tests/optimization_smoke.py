"""Regression tests for bounded caches, lazy covers, progress and asynchronous
media preparation. All media is local synthetic silence; no actual Telegram."""
import json, os, sys, tempfile, time, threading, wave, subprocess
from pathlib import Path
from collections import OrderedDict
from unittest.mock import patch

SRC=Path(__file__).resolve().parents[1]/"src"
sys.path[:0]=[str(SRC/"native"),str(SRC)]
os.environ.update(QT_QPA_PLATFORM="offscreen",QT_QUICK_BACKEND="software")
from PySide6.QtCore import QCoreApplication,QEvent,QUrl
from PySide6.QtQml import QQmlApplicationEngine,QQmlExpression
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtWidgets import QApplication
from PIL import Image

def run(root):
    os.environ["MLF_ACCOUNT_DIR"]=str(root)
    import poster
    poster.BASE,poster.QUEUE,poster.DONE=root,root/"queue",root/"done"
    poster.QUEUE.mkdir();poster.DONE.mkdir()
    import tgbot_lite
    tgbot_lite.install()
    import appsettings as A, frame, memo, library, montage, songinfo, fsutil
    A.SETTINGS_FILE=root/"settings.json";A.STATE_FILE=root/"state.json";memo.FILE=root/"cache.json"
    A.put(tag_artist="MusicLF",look="pulse",start_page="player",mode="dark",mode_follow=False,
          auto_mode=False,ui_motion=True,lite_mode=False,pin_hash="")
    A.put_state(q_state={"used":list(range(8347))})
    a=A.load();a["menu_order"].clear();assert A.load()["menu_order"]
    a=A.load_state();a["q_state"]["used"].clear();assert len(A.load_state()["q_state"]["used"])==8347
    fsutil.atomic_write_text(A.STATE_FILE,json.dumps({"q_state":{"used":[3,4]}}))
    assert A.load_state()["q_state"]["used"]==[3,4]
    # While the disk cache is writing, other threads can read/store metadata.
    original=fsutil.atomic_write_text
    started,release=threading.Event(),threading.Event()
    def slow_write(path,text,*args,**kw):
        if Path(path)==memo.FILE:
            started.set();assert release.wait(3)
        return original(path,text,*args,**kw)
    memo._DATA=OrderedDict();memo.MAX_ITEMS=128
    for i in range(150):memo.raw_put(str(i),i)
    assert len(memo._DATA)==128 and memo.raw("0") is None and memo.raw("149")==149
    with patch.object(fsutil,"atomic_write_text",slow_write):
        th=threading.Thread(target=memo.flush);th.start()
        assert started.wait(2)
        t=time.monotonic();memo.raw_put("during_flush",123);assert memo.raw("during_flush")==123
        assert time.monotonic()-t<.15
        release.set();th.join(3);assert not th.is_alive()
    memo.flush();assert json.loads(memo.FILE.read_text())["during_flush"]==123
    # Multiple simultaneous views share the same scan.
    md=library.music_dir();vd=library.video_dir();calls=[]
    def slow_files(path,ext):calls.append(path);time.sleep(.05);return []
    library.invalidate()
    with patch.object(library,"_files",slow_files):
        out=[];gate=threading.Barrier(5)
        def scan():gate.wait();out.append(library.scan())
        ts=[threading.Thread(target=scan) for _ in range(5)]
        for t in ts:t.start()
        for t in ts:t.join(4)
        assert len(out)==5 and len(calls)==2,(len(out),calls)
        assert all(x is out[0] for x in out)
        fsutil.atomic_write_text(root/"unrelated.json","{}")
        assert library.scan() is out[0] and len(calls)==2
    # Metadata from library and player share one underlying tags read.
    song=md/"track.mp3";song.write_bytes(b"dummy metadata fixture");st=song.stat()
    fake={"t":"Title","a":"Artist","d":61.2,"g":[],"r":44100,"b":128000}
    with patch.object(songinfo,"_read",return_value=fake) as read:
        assert songinfo.get(song)["d"]==61.2
        assert library._song_meta(song,(str(song),st.st_size,st.st_mtime_ns),st)["dur"]==61
        assert read.call_count==1
    import audiofix
    probe_calls=[]
    def mock_probe(fp,path):
        probe_calls.append(path);time.sleep(.12)
        return {"format":{"duration":"1.0"},"streams":[]}
    with patch.object(audiofix,"_tool",return_value="ffprobe"),patch.object(audiofix,"_probe_raw",side_effect=mock_probe):
        out=[];gate=threading.Barrier(5)
        def probe():gate.wait();out.append(audiofix.probe(song))
        ts=[threading.Thread(target=probe) for _ in range(5)]
        for t in ts:t.start()
        for t in ts:t.join(4)
        assert len(probe_calls)==1 and len(out)==5 and all(x["format"]["duration"]=="1.0" for x in out)
    import batchstudio as bs, playerstudio, filesview, queuestudio, newstudio, adstudio, historystudio, settingsstudio, todaystudio
    # Progress requests must never scan libraries, drafts, archive or full settings.
    for mod in (bs,queuestudio,newstudio,adstudio,historystudio,settingsstudio,todaystudio):
        with patch.object(mod,"state",side_effect=AssertionError("full state read on progress")):
            r=mod.handle({"op":"progress"})
            assert r["ok"] and "job" in r and "msg" in r
    with patch.object(todaystudio,"state",side_effect=AssertionError("full scan for next preview")),patch.object(todaystudio,"_next",return_value={"id":"fixture","probe":True}):
        assert todaystudio.handle({"op":"next_preview"})["next"]["probe"]
    # Native files tab no longer warms up to 150 browser-only transcodes.
    import tgview
    lib={"videos":[{"path":vd/"dummy.mp4","rel":"video/dummy.mp4","name":"dummy.mp4","size":100,"mtime":0}],"songs":[],"busy":[],"dirs":(vd,md)}
    frame.LAZY["covers"]=True
    with patch.object(library,"scan",return_value=lib),patch.object(library,"duplicates",return_value=set()),patch.object(bs,"_want_probe"),patch.object(tgview,"warm") as warm:
        assert filesview.state()["videos"] and warm.call_count==0
    # Huge player lists do not request the 400 old blanket thumbnails.
    rows=[]
    for i in range(300):
        p=md/f"Test {i:03}.mp3";p.write_bytes(b"fixture")
        rows.append({"path":p,"t":p.stem,"a":"Test","s":"Test","d":60,"e":False,"k":"music","n":1})
    with patch.object(playerstudio,"tracks",return_value=rows),patch.object(montage,"old_name",side_effect=lambda p:p.stem),patch.object(montage,"has",return_value=False),patch.object(bs,"_cover",side_effect=AssertionError("blanket cover request")):
        tracks=playerstudio.state("music")["items"]
    assert len(tracks)==300 and all(not x["c"] for x in tracks)
    thumb=root/"thumb.png";Image.new("RGB",(64,64),"#2a8b91").save(thumb)
    fetched=[]
    def fake_cover(p,priority=False):
        fetched.append(str(p));return True,bs._reg(thumb)
    with patch.object(bs,"cover",side_effect=fake_cover):
        r=playerstudio.covers([str(x["path"]) for x in rows])
        assert len(r["covers"])==32 and len(fetched)==32
        assert playerstudio.covers(["/etc/passwd"])["covers"]["/etc/passwd"]==""
    fetched.clear()
    # Actual native Player list: initial work only for visible rows; scrolling
    # fetches distant items, without a full-list rerender.
    app=QApplication([])
    A.put(start_page="player",seen_changes="9999")
    import bridge
    bridge.PLAY=root/"play";bridge.PREFS=root/"native_ui.json"
    old_info=bridge.info
    bridge.info=lambda:dict(old_info(),setup=False,news=[],start="player",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    playerstudio.state=lambda source:{"ok":True,"src":source,"items":tracks,"cut":0}
    engine=QQmlApplicationEngine();br=bridge.Bridge();warnings=[]
    engine.warnings.connect(lambda rs:warnings.extend(x.toString() for x in rs))
    engine.rootContext().setContextProperty("backend",br)
    engine.addImportPath(str(SRC/"native"));engine.load(QUrl.fromLocalFile(str(SRC/"native/Main.qml")))
    win=engine.rootObjects()[0];win.resize(1360,800);win.show();win.requestActivate()
    def js(code):
        e=QQmlExpression(engine.contextForObject(win),win,code);v,_=e.evaluate()
        assert not e.hasError(),e.error().toString();return v
    def until(fn,seconds=10):
        stop=time.monotonic()+seconds
        while not fn():
            assert time.monotonic()<stop,warnings
            app.processEvents();time.sleep(.01)
    def settle(seconds=.2):
        stop=time.monotonic()+seconds
        while time.monotonic()<stop:app.processEvents();time.sleep(.01)
    def find(item,name):
        if item.objectName()==name:return item
        for x in item.childItems():
            a=find(x,name)
            if a:return a
    try:
        with patch.object(bs,"cover",side_effect=fake_cover):
            until(lambda:js("App.visualActive && pages.item.loaded"))
            until(lambda:len(fetched)>=8)
            settle(.4)
            initial=len(set(fetched))
            assert initial<=32,initial
            lv=find(win.contentItem(),"playerTrackList")
            assert lv
            lv.setProperty("contentY",54*220);settle(.10)
            until(lambda:any("Test 220" in p for p in fetched))
            assert len(set(fetched))<=initial+32
            assert js("pages.item.items.length") == 300
        # Play three silent WAVs in rapid succession while first copy waits.
        # All player calls return immediately; obsolete queued request is skipped.
        wavs=[]
        for i in range(3):
            p=root/f"audio{i}.wav"
            with wave.open(str(p),"wb") as f:
                f.setparams((1,2,8000,0,"NONE","not compressed"));f.writeframes(b"\0\0"*8000*5)
            wavs.append({"p":str(p),"u":QUrl.fromLocalFile(str(p)).toString(),"t":p.stem,"a":"Test","d":5,"c":"","s":"","k":"music","n":1})
        orig=bridge.shutil.copyfile;copied=[];started=threading.Event();release=threading.Event()
        def slow_copy(src,dst,*args,**kw):
            copied.append(Path(src).name)
            if Path(src).name=="audio0.wav":started.set();assert release.wait(4)
            return orig(src,dst,*args,**kw)
        with patch.object(bridge.shutil,"copyfile",slow_copy):
            start=time.monotonic();js("App.playList("+json.dumps(wavs)+",0,'async')")
            assert time.monotonic()-start<.20
            until(started.is_set)
            js("App.deck.next(false);App.deck.next(false)")
            assert js("App.deck.preparing && App.deck.track.t==='audio2'")
            assert not js("App.deck.playing")
            release.set();until(lambda:js("App.deck.playing && !App.deck.preparing"))
            assert js("App.deck.track.t==='audio2'"),copied
            assert copied==["audio0.wav","audio2.wav"],copied
            js("App.deck.close()")
        # Remove dummy audio fixtures before loading actual library pages;
        # these placeholders were only for the lazy list test.
        for x in rows:x["path"].unlink()
        song.unlink()
        library.invalidate()
        # Actual media preview and sound mixing UI using a synthetic silent clip.
        clip=vd/"Test demo.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=teal:s=320x180:r=24","-t","4","-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(clip)],check=True,timeout=20)
        old=time.time()-120;os.utime(clip,(old,old));library.invalidate()
        # Main navigation loads real data through each affected page.
        for page in ("batch","files","queue","new","ads","history","today","settings"):
            js("App.go("+repr(page)+")")
            until(lambda:js("App.page==="+repr(page)+" && pages.item!==null"))
            if page=="settings":
                until(lambda:js("!!pages.item.vals"))
            else:
                until(lambda:js("!!pages.item.s"))
            if page=="today":
                # Actual page should not rebuild the dashboard at each job tick.
                with todaystudio.RUN._lock:
                    todaystudio.RUN.job={"label":"Test","step":"Initial","t0":time.time()}
                js("pages.item.act('state')")
                until(lambda:js("!!pages.item.s.job"))
                with patch.object(todaystudio,"state",wraps=todaystudio.state) as full:
                    with todaystudio.RUN._lock:
                        todaystudio.RUN.job["step"]="RAM progress"
                    js("pages.item.pollNow(false)")
                    until(lambda:js("pages.item.s.job.step==='RAM progress'"))
                    assert full.call_count==0,full.call_count
                    with todaystudio.RUN._lock:todaystudio.RUN.job=None
                    js("pages.item.pollNow(false)")
                    until(lambda:js("!pages.item.s.job"))
                    assert full.call_count==1,full.call_count
            if page=="files":
                rel=clip.relative_to(root).as_posix()
                until(lambda:js("pages.item.s.videos.length===1"))
                js("pages.item.choose("+repr(rel)+")")
                box=find(win.contentItem(),"videoPreviewBox");assert box
                e=QQmlExpression(engine.contextForObject(box),box,"start()");e.evaluate();assert not e.hasError(),e.error().toString()
                until(lambda:find(win.contentItem(),"videoPlayback"))
                vp=find(win.contentItem(),"videoPlayback")
                until(lambda:not vp.property("preparing") and vp.property("playing"))
                js("App.pauseVideos()");until(lambda:not vp.property("playing"))
                js("App.freeFiles();pages.item.lab=true")
                until(lambda:find(win.contentItem(),"soundLab"))
                sl=find(win.contentItem(),"soundLab")
                until(lambda:not sl.property("waitingVideo"))
                e=QQmlExpression(engine.contextForObject(sl),sl,"take("+json.dumps(wavs[1])+")");e.evaluate();assert not e.hasError(),e.error().toString()
                until(lambda:not sl.property("waitingAudio") and sl.property("on"))
                e=QQmlExpression(engine.contextForObject(sl),sl,"halt()");e.evaluate();assert not e.hasError()
                until(lambda:not sl.property("on"))
                js("pages.item.lab=false")
            settle(.08)
        assert not warnings,warnings
        print("OK: isolated settings/state, nonblocking bounded cache, one scan across 5 callers, one metadata read and one concurrent ffprobe, 7 RAM-only progress endpoints, native no speculative transcode, visible-only covers, async media switch, video preview/sound lab, affected tabs.")
    finally:
        br._media_pool.waitForDone(4000);br._pool.waitForDone(4000)
        engine.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-opt-") as tmp:run(Path(tmp))
