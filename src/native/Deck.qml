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
    readonly property var track: at >= 0 && order[at] !== undefined ? list[order[at]] : null
    readonly property bool playing: mp.playing
    readonly property bool waveVisible: ((App.page === "player" && Theme.pulse) || App.page === "standby") && backend.shown && (!Window.window || Window.window.visibility !== Window.Minimized) && !App.info.pin && Theme.motion && !Theme.lite
    readonly property bool waveRunning: waveVisible && playing
    function configureWave() { if (mp && typeof mp.audioBufferOutput !== "undefined") mp.audioBufferOutput = waveRunning ? backend.waveOutput() : null }
    onWaveVisibleChanged: configureWave()
    Component.onCompleted: configureWave()
    onWaveRunningChanged: { configureWave(); backend.waveActive(waveRunning) }
    onTrackChanged: backend.waveReset()
    readonly property real pos: mp.position / 1000
    readonly property real len: mp.duration > 0 ? mp.duration / 1000 : track ? track.d : 0
    function mix(first) { const a = list.map((_, i) => i).filter(i => i !== first); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return first >= 0 ? [first].concat(a) : a }
    function start(l, i, k) { list = l; key = k; order = shuffle ? mix(i) : l.map((_, n) => n); at = shuffle ? 0 : Math.max(0, i); load() }
    function load() { fails = 0; open() }
    function open() { if (!track) return; const u = backend.play(track.u); if (!u) { skip(); return } mp.source = u; mp.play() }
    function skip() { if (++fails < Math.min(8, list.length)) next(true); else { mp.stop(); App.toast("Файли цього списку вже перемістили. Онови «Плеєр»", "warn") } }
    function toggle() { if (!track) return; if (mp.playing) mp.pause(); else { App.stopSounds(); App.pauseVideos(); if (String(mp.source)) mp.play(); else open() } }
    function play() { if (track && !mp.playing) toggle() }
    function pause() { mp.pause() }
    function stop() { mp.stop() }
    function next(auto) { if (!list.length) return; if (at + 1 >= order.length) { if (!repeat && auto) { mp.stop(); return } if (shuffle) order = mix(-1); at = 0 } else at++; open() }
    function prev() { if (pos > 4 || at < 1) { mp.position = 0; if (!mp.playing) toggle(); return } at--; open() }
    function playNext(t) { const l = list.concat([t]), o = order.slice(); o.splice(at + 1, 0, l.length - 1); list = l; order = o }
    function seek(k) { if (mp.duration > 0) { backend.waveReset(); mp.position = k * mp.duration } }
    function setShuffle(v) { shuffle = v; App.setPref("pl_shuffle", v); const cur = order[at]; if (cur === undefined) return; order = v ? mix(cur) : list.map((_, n) => n); at = v ? 0 : cur }
    function setRepeat(v) { repeat = v; App.setPref("pl_repeat", v) }
    function drop(u) { if (track && track.u === u) next(false) }
    function close() { mp.stop(); mp.source = ""; at = -1; list = []; order = []; key = "" }
    MediaPlayer {
        id: mp
        audioOutput: AudioOutput { volume: App.vol }
        onSourceChanged: backend.waveReset()
        onMediaStatusChanged: if (mediaStatus === MediaPlayer.EndOfMedia) { if (d.repeat === 2) { position = 0; play() } else d.next(true) } else if (mediaStatus === MediaPlayer.BufferedMedia) d.fails = 0
        onErrorOccurred: (e, text) => d.skip()
    }
}
