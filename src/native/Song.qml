import QtQuick

// Рядок пісні: обкладинка, назва, виконавець, тривалість, ▶. m — {t, a, c, d, u, e8}
Item {
    id: s
    property var m: null
    property real side: 42
    property string note            // додаток після виконавця
    default property alias extra: tail.data
    readonly property bool on: !!m && App.songOn && App.song === m.u
    width: parent ? parent.width : 0; height: side + 8
    Rectangle { y: 4; width: s.side; height: s.side; radius: Theme.r(8); color: Theme.box
        Icon { anchors.centerIn: parent; visible: !cv.ready; name: "note"; size: s.side * .45; color: Theme.faint }
        RoundImg { id: cv; songTitle: s.m && s.m.t || ""; anchors.fill: parent; radius: Theme.r(8); source: s.m && s.m.c || "" } }
    Column { x: s.side + 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - tail.width - 10
        Row { spacing: 7; Txt { text: s.m ? s.m.t : ""; font.weight: 600; width: Math.min(implicitWidth, s.width - s.side - 22 - tail.width - (tg.visible ? 34 : 0)) } Tag { id: tg; visible: !!s.m && !!s.m.e8; text: "8D"; ink: Theme.link; anchors.verticalCenter: parent.verticalCenter } }
        Txt { width: parent.width; text: s.m ? (s.m.a || "") + (s.note ? (s.m.a ? " · " : "") + s.note : "") : ""; color: Theme.muted; font.pixelSize: 13; visible: !!text } }
    Row { id: tail; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 10; layoutDirection: Qt.RightToLeft
        Rectangle { visible: !!s.m && !!s.m.u; width: 34; height: 34; radius: Theme.r(17); anchors.verticalCenter: parent.verticalCenter; color: s.on || ph.hovered ? Theme.accent : Theme.btn; border.color: Theme.btnEdge
            Icon { anchors.centerIn: parent; name: s.on ? "pause" : "play"; size: 17; color: s.on || ph.hovered ? Theme.on : Theme.text }
            HoverHandler { id: ph } MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: App.playSong(s.m.u) } }
        Txt { anchors.verticalCenter: parent.verticalCenter; text: s.m && s.m.d ? App.dur(s.m.d) : ""; color: Theme.muted; font.pixelSize: 13; visible: !!text } }
}
