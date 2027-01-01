import QtQuick

// Кадр відео з кнопкою ▶; клік — відео грає тут же. path — шлях до файлу, thumb — кадр
Rectangle {
    id: v
    objectName: "videoPreviewBox"
    property string path
    property string thumb
    property string key: path          // інший файл за тією ж адресою — змінити ключ
    readonly property bool wide: pic.ready && pic.wide
    readonly property alias playing: ld.active
    function stop() { ld.active = false; ld.source = "" }
    function start() { const u = backend.file(v.path); if (!u) { App.toast("Файлу вже немає", "error"); return } ld.setSource("Video.qml", {url: u}); ld.active = true }
    radius: Theme.r(13); color: "#000"
    onKeyChanged: stop()
    RoundImg { id: pic; anchors.fill: parent; radius: v.radius; decodeSide: Math.max(1,v.width); visible: !ld.active; source: v.thumb }
    Rectangle {
        visible: !ld.active && !!v.path; anchors.centerIn: parent; width: 56; height: 56; radius: Theme.r(28); color: vh.hovered ? Theme.accent : Qt.rgba(0, 0, 0, .6)
        Icon { anchors.centerIn: parent; name: "play"; size: 27; color: "#fff" }
        HoverHandler { id: vh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: v.start() }
    }
    Loader { id: ld; anchors.fill: parent; active: false }
    Connections { target: App; function onCloseVideos() { v.stop() } }
}
