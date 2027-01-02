"""Test actual decoded audio and UI using original synthetic tones, with no Telegram."""
import json
import math
import os
import struct
import sys
import tempfile
import time
import wave
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
from PySide6.QtCore import QCoreApplication, QEvent, QUrl, QByteArray
from PySide6.QtQml import QQmlApplicationEngine, QQmlExpression
from PySide6.QtQuick import QQuickWindow, QQuickItem
from PySide6.QtGui import QWindow
from PySide6.QtMultimedia import QAudioBuffer, QAudioFormat
from PySide6.QtWidgets import QApplication

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path[:0] = [str(SRC / "native"), str(SRC)]


def run(folder):
    os.environ["MLF_ACCOUNT_DIR"] = str(folder)
    import poster
    poster.BASE, poster.QUEUE, poster.DONE = folder, folder / "queue", folder / "done"
    import tgbot_lite
    tgbot_lite.install()
    import appsettings
    import bridge
    from wavemeter import audio_levels, audio_features

    fmt = QAudioFormat()
    fmt.setSampleRate(48000)
    fmt.setChannelCount(2)
    fmt.setSampleFormat(QAudioFormat.Int16)
    def pcm(freq, amp, n=2048, opposite=True):
        out = bytearray()
        for i in range(n):
            x = int(amp * math.sin(2 * math.pi * freq * i / 48000))
            out.extend(struct.pack("<hh", x, -x if opposite else x))
        return bytes(out)
    def levels(freq, amp):
        return audio_levels(QAudioBuffer(QByteArray(pcm(freq, amp)), fmt))
    assert levels(80,0) == (0.,0.,0.,0.)
    low = levels(80,16000)
    hi = levels(4000,16000)
    assert low[1] > .5 and low[3] < .1
    assert hi[3] > .5 and hi[1] < .1
    assert levels(80,600)[0] < low[0]/2
    b=QAudioBuffer(QByteArray(pcm(80,16000)),fmt)
    f=audio_features(b)
    assert len(f)==28 and max(f[4:12])>.3 and max(f[16:])<.05
    high=audio_features(QAudioBuffer(QByteArray(pcm(4000,16000)),fmt))
    assert max(high[16:])>.3 and max(high[4:12])<.05
    # WAV alternates silence, quiet mid then strong bass and highs.
    path=folder/"tone.wav"
    segments=[(80,0),(440,700),(80,20000),(4000,15000),(80,0)]
    with wave.open(str(path),"wb") as out:
        out.setparams((2,2,48000,0,"NONE","not compressed"))
        for freq,amp in segments:
            out.writeframes(pcm(freq,amp,48000))
    app=QApplication([])
    appsettings.put(start_page="player",look="pulse",mode="dark",mode_follow=False,auto_mode=False,ui_motion=True,lite_mode=False,pin_hash="")
    old=bridge.info
    bridge.info=lambda:dict(old(),setup=False,news=[],start="player",memory=False,upd=None)
    bridge.rail=lambda:{"ok":False}
    import standbystudio
    standbystudio.handle=lambda _:{"ok":False}
    bridge.PLAY=folder/"play"
    br=bridge.Bridge()
    engine=QQmlApplicationEngine()
    warnings=[]
    engine.warnings.connect(lambda messages:warnings.extend(x.toString() for x in messages))
    engine.rootContext().setContextProperty("backend",br)
    engine.addImportPath(str(SRC/"native"))
    engine.load(QUrl.fromLocalFile(str(SRC/"native/Main.qml")))
    win=engine.rootObjects()[0];win.resize(1350,750);win.show();win.requestActivate()
    other=QWindow();other.resize(250,180)

    def js(code):
        e=QQmlExpression(engine.contextForObject(win),win,code)
        val,_=e.evaluate()
        assert not e.hasError(),e.error().toString()
        return val
    def until(fn,delay=8):
        stop=time.monotonic()+delay
        while not fn():
            assert time.monotonic()<stop,(warnings,br.waveLevels())
            app.processEvents();time.sleep(.01)
    try:
        until(lambda:js("App.page === 'player' && Theme.pulse"))
        tracks=[{"u":QUrl.fromLocalFile(str(path)).toString(),"t":"Tone","a":"Test","d":5,"p":str(path),"c":"","s":"Test","o":"","k":"queue","m":False}]
        js("App.playList("+json.dumps(tracks)+", 0, 'test')")
        until(lambda:js("App.deck && App.deck.waveRunning"))
        assert br._wave_meter is not None
        # Real QMediaPlayer audio decoder must provide nonzero measured audio buffers.
        until(lambda:br._wave_meter.count>0)
        until(lambda:br.waveLevels()[0]>.2)
        pulse=win.findChild(QQuickItem,"musicPulseWave")
        assert pulse is not None
        canvas=pulse.findChild(QQuickItem,"pulseWaveCanvas")
        assert canvas is not None
        until(lambda:canvas.property("amp")>.12 and canvas.property("phase")>0)
        js("App.deck.pause()")
        until(lambda:not js("App.deck.waveRunning"))
        assert br.waveLevels()==[0.,0.,0.,0.]
        frozen=canvas.property("phase")
        end=time.monotonic()+.15
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
        assert canvas.property("phase")==frozen
        js("App.deck.seek(.45)")
        js("App.deck.play()")
        until(lambda:br.waveLevels()[1]>.5)
        assert not win.grabWindow().isNull()
        if os.environ.get("MLF_WAVE_SCREENSHOT"):
            win.grabWindow().save(os.environ["MLF_WAVE_SCREENSHOT"])
        # Switch to another window while MusicLF stays visible. Audio must
        # keep progressing, but the decoder meter and animated wave must stop.
        js("App.deck.seek(.30)")
        other.show();other.requestActivate()
        until(lambda:not js("App.visualActive") and js("App.foreground"))
        assert js("!Theme.motion && Theme.motionEnabled && App.deck.playing && !App.deck.waveRunning")
        assert br.waveLevels()==[0.,0.,0.,0.]
        at=js("App.deck.pos");phase=canvas.property("phase")
        until(lambda:js("App.deck.pos")>at+.10)
        assert canvas.property("phase")==phase
        win.requestActivate();until(lambda:js("App.visualActive && App.deck.waveRunning"))
        other.hide()
        js("App.deck.seek(.45)")
        js("App.go('notes')")
        until(lambda:not js("App.deck.waveRunning"))
        assert br.waveLevels()==[0.,0.,0.,0.] and js("App.deck.playing")
        js("App.go('standby')")
        until(lambda:js("App.deck.waveRunning"))
        planet=win.findChild(QQuickItem,"standbyGlobe")
        until(lambda:planet and planet.property("musicMix")>.45)
        until(lambda:max(planet.property("musicBands").toVariant())>.2)
        crown=win.findChild(QQuickItem,"musicCrown")
        assert crown and crown.isVisible()
        assert planet.property("visualRunning")
        # The audio analyzer is detached when the globe crown isn't visible.
        planet.setProperty("lz",math.log(2.5))
        until(lambda:not js("App.deck.waveRunning"))
        assert js("App.deck.playing") and br.waveLevels()==[0.,0.,0.,0.]
        planet.setProperty("lz",0.)
        until(lambda:js("App.deck.waveRunning"))
        planet.setProperty("flatMap",True)
        until(lambda:not js("App.deck.waveRunning"))
        assert js("App.deck.playing")
        planet.setProperty("flatMap",False)
        until(lambda:js("App.deck.waveRunning"))
        js("App.deck.seek(.30)")
        other.show();other.requestActivate()
        until(lambda:not js("App.visualActive") and not planet.property("visualRunning"))
        assert js("App.foreground && App.deck.playing && !App.deck.waveRunning")
        tm=planet.property("t");lon=planet.property("lon");at=js("App.deck.pos")
        until(lambda:js("App.deck.pos")>at+.10)
        assert planet.property("t")==tm and planet.property("lon")==lon and planet.property("musicMix")==0.
        win.requestActivate();until(lambda:js("App.visualActive && App.deck.waveRunning") and planet.property("visualRunning"))
        other.hide()
        until(lambda:planet.property("t")>tm)
        js("App.deck.seek(.45)")
        if os.environ.get("MLF_PLANET_SCREENSHOT"):
            win.grabWindow().save(os.environ["MLF_PLANET_SCREENSHOT"])
        js("App.deck.pause()")
        until(lambda:planet.property("musicMix")<.04)
        js("App.deck.seek(.45)");js("App.deck.play()")
        until(lambda:planet.property("musicMix")>.3)
        js("App.go('player')")
        until(lambda:js("App.deck.waveRunning"))
        # Profiles retain actual decoded visualization; min/tray suspend only visual meter.
        for profile in ("eco","high","balanced"):
            appsettings.put(performance_profile=profile)
            br.relook();app.processEvents()
            assert js("Theme.performance")==profile
            assert js("App.deck.waveRunning") and js("App.deck.playing")
        win.showMinimized();until(lambda:not js("App.visualActive") and not js("App.deck.waveRunning"))
        assert js("App.deck.playing")
        win.showNormal();win.requestActivate();until(lambda:js("App.visualActive && App.deck.waveRunning"))
        win.hide();br.set_shown(False)
        until(lambda:not js("App.deck.waveRunning"))
        assert js("App.deck.playing") and not js("App.foreground")
        assert br.waveLevels()==[0.,0.,0.,0.]
        br.set_shown(True);win.show();win.requestActivate()
        until(lambda:js("App.deck.waveRunning"))
        assert js("App.deck.playing")
        appsettings.put(lite_mode=True)
        br.relook();app.processEvents()
        assert not js("App.deck.waveRunning")
        assert br.waveLevels()==[0.,0.,0.,0.]
        js("App.deck.close()")
        assert not warnings,warnings
        print("OK: real audio, focus loss pauses visual metering and globe without pausing audio, focus return, minimize/tray and lite mode.")
    finally:
        if js("!!App.deck"):js("App.deck.close()")
        other.close();other.deleteLater()
        win.hide();br.set_shown(False)
        end=time.monotonic()+.25
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
        br._media_pool.waitForDone(4000);br._pool.waitForDone(4000)
        br.savePrefs()
        end=time.monotonic()+.2
        while time.monotonic()<end:app.processEvents();time.sleep(.01)
        win.releaseResources()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        app.processEvents()


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="mlf-wave-") as td:
        run(Path(td))
