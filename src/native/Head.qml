import QtQuick

// Заголовок сторінки: «←», назва, під нею — пояснення
Item {
    id: h
    property string title
    property bool audioReactive: false
    property bool audioPlaying: audioReactive
    readonly property bool waveShown: visible && Theme.pulse && !Theme.lite && ribbon.width >= 210
    property string sub
    default property alias extra: right.data
    width: parent ? parent.width : 0; height: 74
    Rectangle {
        id: bk
        width: 36; height: 36; radius: Theme.r(9); y: 1; visible: App.hist.length > 0
        color: bh.hovered ? Theme.accent : Theme.btn; border.color: Theme.btnEdge
        Icon { anchors.centerIn: parent; name: "back"; size: 17; weight: 2.2; color: bh.hovered ? Theme.on : Theme.text }
        HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: App.back() }
        Tip { text: "Назад: " + App.name(App.hist[App.hist.length - 1] || ""); shown: bh.hovered }
    }
    PulseWave {
        id:ribbon
        x: heading.x + heading.implicitWidth + 34; y: -21
        width: Math.max(0, h.width - x - right.width - 24); height: 72
        reactive: h.audioReactive
        playing: h.audioPlaying
        visible: width >= 210; opacity: Theme.dark ? .83 : .68
    }
    Txt { id: heading; x: bk.visible ? 52 : 0; y: -4; height: 46; text: h.title; color: Theme.outInk; font.pixelSize: Theme.px(48, 31); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
    Txt { y: 46; text: h.sub; font.pixelSize: 13; color: Theme.outMuted; width: parent.width - right.width - 20 }
    Row { id: right; anchors.right: parent.right; y: 2; spacing: 8 }
}
