import QtQuick
import QtMultimedia
import QtQuick.Window

// Програвач списку пісень: грає й на інших вкладках, керують ним «Плеєр» і смужка в меню
Item {
    id: d
    property var list: []
    property var order: []           // у якому порядку грати (для «навмання» — перемішаний)
    property int at: -1              // місце в order
    property string key              // з якого списку (джерело | фільтр | порядок)
    property bool shuffle: App.pref("pl_shuffle", false)
    property int repeat: App.pref("pl_repeat", 1)      // 0 — ні, 1 — весь список, 2 — одну
    property int fails: 0
    property int prepareSeq: 0
    property bool preparing: false
    property bool wantPlay: false
    property string currentCover: ""
    property int artSeq: 0
    function loadCover() {
        if (!track || !track.p || !App.visualActive || currentCover) return
        const token=artSeq,path=track.p
        App.call("pl",{op:"covers",paths:[path]},r=>{
            if(token!==artSeq || !track || track.p!==path || !r.ok)return
            if(r.covers && r.covers[path]!==undefined)currentCover=r.covers[path] || ""
            else if(r.pending && r.pending.length && App.visualActive)coverRetry.restart()
        })
    }
    Timer { id:coverRetry; interval:650; onTriggered:d.loadCover() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive)d.loadCover();else coverRetry.stop()} }
    readonly property var track: at >= 0 && order[at] !== undefined ? list[order[at]] : null
    readonly property bool playing: mp.playing
    readonly property bool activePlay: preparing ? wantPlay : playing
    readonly property bool waveVisible: ((App.page === "player" && (App.playerFocus ? App.playerFocusLayout === "cover" : App.playerWaveShown)) || (App.page === "standby" && App.standbyWaveShown)) && App.visualActive && !App.info.pin && Theme.motion && !Theme.lite
    readonly property bool waveRunning: waveVisible && playing
    function configureWave() { if (mp && typeof mp.audioBufferOutput !== "undefined") mp.audioBufferOutput = waveRunning ? backend.waveOutput() : null }
    onWaveVisibleChanged: configureWave()
    Component.onCompleted: configureWave()
    onWaveRunningChanged: { configureWave(); backend.waveActive(waveRunning) }
    onTrackChanged: { backend.waveReset(); ++artSeq; coverRetry.stop(); currentCover=track?track.c || "":""; loadCover() }
    readonly property real pos: mp.position / 1000
    readonly property real len: mp.duration > 0 ? mp.duration / 1000 : track ? track.d : 0
    function mix(first) { const a = list.map((_, i) => i).filter(i => i !== first); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return first >= 0 ? [first].concat(a) : a }
    function start(l, i, k) { list = l; key = k; order = shuffle ? mix(i) : l.map((_, n) => n); at = shuffle ? 0 : Math.max(0, i); load() }
    function load() { fails = 0; open() }
    function open() {
        if (!track) return
        const token=++prepareSeq, source=track.u
        preparing=true; wantPlay=true; mp.stop(); mp.source=""
        App.prepareMedia(source, u => {
            if (token!==prepareSeq || !track || track.u!==source) return
            preparing=false
            if (!u) { if(wantPlay) skip(); return }
            mp.source=u
            if (wantPlay) mp.play()
        }, "deck")
    }
    function skip() { if (++fails < Math.min(8, list.length)) next(true); else { mp.stop(); App.toast("Файли цього списку вже перемістили. Онови «Плеєр»", "warn") } }
    function toggle() {
        if (!track) return
        if (preparing) { wantPlay=!wantPlay; if(wantPlay){App.stopSounds();App.pauseVideos()} return }
        if (mp.playing) pause()
        else { App.stopSounds(); App.pauseVideos(); if (String(mp.source)) { wantPlay=true; mp.play() } else open() }
    }
    function play() { if (preparing) {wantPlay=true;App.stopSounds();App.pauseVideos()} else if (track && !mp.playing) toggle() }
    function pause() { wantPlay=false; mp.pause() }
    function stop() { wantPlay=false; mp.stop() }
    function next(auto) { if (!list.length) return; if (at + 1 >= order.length) { if (!repeat && auto) { stop(); return } if (shuffle) order = mix(-1); at = 0 } else at++; open() }
    function prev() { if (pos > 4 || at < 1) { if(preparing){wantPlay=true;return} mp.position = 0; if (!mp.playing) toggle(); return } at--; open() }
    function playNext(t) { const l = list.concat([t]), o = order.slice(); o.splice(at + 1, 0, l.length - 1); list = l; order = o }
    function seek(k) { if (mp.duration > 0) { backend.waveReset(); mp.position = k * mp.duration } }
    function setShuffle(v) { shuffle = v; App.setPref("pl_shuffle", v); const cur = order[at]; if (cur === undefined) return; order = v ? mix(cur) : list.map((_, n) => n); at = v ? 0 : cur }
    function setRepeat(v) { repeat = v; App.setPref("pl_repeat", v) }
    function drop(u) { if (track && track.u === u) next(false) }
    function close() { ++prepareSeq; preparing=false; wantPlay=false; mp.stop(); mp.source = ""; at = -1; list = []; order = []; key = "" }
    MediaPlayer {
        id: mp
        objectName: "deckMediaPlayer"
        audioOutput: AudioOutput { objectName: "deckAudioOutput"; device: App.audioDevice; volume: App.vol }
        onSourceChanged: backend.waveReset()
        onMediaStatusChanged: if (mp.mediaStatus === MediaPlayer.EndOfMedia && !d.preparing && d.wantPlay) { if (d.repeat === 2) { position = 0; play() } else d.next(true) } else if (mp.mediaStatus === MediaPlayer.BufferedMedia) d.fails = 0
        onErrorOccurred: (e, text) => { if (!d.preparing && d.wantPlay && String(source)) d.skip() }
    }
}
