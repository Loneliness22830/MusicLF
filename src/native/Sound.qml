import QtQuick
import QtMultimedia

// Один програвач пісень на всю програму
Item {
    id: sound
    property int serial: 0
    property bool preparing: false
    property bool wanted: false
    function toggle(url) {
        if (App.song === url) {
            if (preparing) { wanted=!wanted; return }
            if (mp.playing) { wanted=false; mp.pause(); return }
            if (String(mp.source)) { wanted=true; mp.play(); return }
        }
        const token=++serial
        preparing=true; wanted=true
        mp.stop(); mp.source=""; App.song=url
        App.prepareMedia(url,u=>{
            if (token!==serial || App.song!==url) return
            preparing=false
            if (!u) { App.song=""; App.toast("Пісня не відкривається", "error"); return }
            mp.source=u
            if (wanted) mp.play()
        }, "sound")
    }
    function stop() { ++serial; preparing=false; wanted=false; mp.stop(); mp.source = ""; App.song = "" }
    MediaPlayer {
        id: mp
        audioOutput: AudioOutput { device: App.audioDevice; volume: App.vol }
        onPlayingChanged: App.songOn = mp.playing
        onErrorOccurred: (e, text) => App.toast("Пісня не відкривається: " + text, "error")
    }
}
