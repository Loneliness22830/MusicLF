import QtQuick
import QtMultimedia

// Перегляд відео поста: грає сам файл, без перетворень
Item {
    id: v
    objectName: "videoPlayback"
    readonly property bool playing: mp.playing
    property string url
    property string poster
    property bool preparing: true
    property bool wanted: true
    property int serial: 0
    function prepare() {
        const token=++serial
        preparing=true; mp.stop(); mp.source=""
        App.prepareMedia(v.url,u=>{
            if (!v || token!==serial) return
            preparing=false
            if (!u) { App.toast("Відео не відкривається", "error"); return }
            mp.source=u
            if (wanted) mp.play()
        }, "video-preview")
    }
    Component.onCompleted: prepare()
    function halt() { wanted=false; mp.pause() }
    Connections { target: App; function onPlaySong() { v.halt() } function onPauseVideos() { v.halt() } }
    MediaPlayer {
        id: mp
        videoOutput: out
        onPlayingChanged: if (mp.playing) App.hush()
        audioOutput: AudioOutput { id: ao; device: App.audioDevice; volume: App.vol }
        onErrorOccurred: (e, text) => { App.toast("Відео не відкривається тут — відкрий папку поста", "error") }
        onMediaStatusChanged: if (mp.mediaStatus === MediaPlayer.EndOfMedia) { mp.position = 0 }
    }
    VideoOutput { id: out; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectFit }
    HoverHandler { id: hov }
    TapHandler { onTapped: { if (v.preparing) v.wanted=!v.wanted; else if (mp.playing) v.halt(); else { v.wanted=true; mp.play() } } }
    Rectangle {
        anchors.centerIn: parent; width: 54; height: 54; radius: Theme.r(27); color: Qt.rgba(0, 0, 0, .55); visible: !mp.playing
        Icon { anchors.centerIn: parent; name: "play"; color: "#fff"; size: 26 }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 58; opacity: hov.hovered || !mp.playing ? 1 : 0
        gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Qt.rgba(0, 0, 0, .8) } }
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 150 } }
        Txt { x: 12; y: 30; text: App.dur(mp.position / 1000) + " / " + App.dur(mp.duration / 1000); color: "#fff"; font.pixelSize: 12 }
        Icon { anchors { right: parent.right; rightMargin: 12 } y: 29; name: ao.muted ? "mute" : "volume"; size: 18; color: "#fff"; TapHandler { onTapped: ao.muted = !ao.muted } }
        Rectangle {
            id: line
            x: 12; y: 20; width: parent.width - 24; height: 4; radius: Theme.r(2); color: Qt.rgba(1, 1, 1, .28)
            Rectangle { height: 4; radius: Theme.r(2); color: Theme.accent; width: mp.duration ? parent.width * mp.position / mp.duration : 0 }
            MouseArea { anchors { fill: parent; topMargin: -9; bottomMargin: -7 } cursorShape: Qt.PointingHandCursor
                function to(x) { mp.position = Math.max(0, Math.min(1, x / width)) * mp.duration }
                onPressed: e => to(e.x); onPositionChanged: e => to(e.x) }
        }
    }
}
