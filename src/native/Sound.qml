import QtQuick
import QtMultimedia

// Один програвач пісень на всю програму
Item {
    function toggle(url) {
        if (App.song === url && mp.playing) { mp.pause(); return }
        if (App.song !== url) { mp.source = backend.play(url); App.song = url }
        mp.play()
    }
    function stop() { mp.stop(); mp.source = ""; App.song = "" }
    MediaPlayer {
        id: mp
        audioOutput: AudioOutput { volume: App.vol }
        onPlayingChanged: App.songOn = playing
        onErrorOccurred: (e, text) => App.toast("Пісня не відкривається: " + text, "error")
    }
}
