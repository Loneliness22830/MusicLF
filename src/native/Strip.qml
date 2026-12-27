import QtQuick

// Смужка-повідомлення, що лишається, поки її не прочитають. m — {kind, text}
Rectangle {
    id: s
    property var m: null
    property string button: "Зрозуміло"
    property string action                 // друга кнопка (необов'язково)
    signal seen()
    signal acted()
    readonly property color c: !m ? Theme.accent : m.kind === "ok" ? Theme.good : m.kind === "warn" ? Theme.warn : m.kind === "info" ? Theme.accent : Theme.bad
    visible: !!m; width: parent ? parent.width : 0; height: visible ? Math.max(tx.height + 24, 46) : 0; radius: Theme.r(12); color: Theme.a(c, .13); border.color: Theme.a(c, .38)
    Icon { x: 15; anchors.verticalCenter: parent.verticalCenter; name: s.m && s.m.kind === "ok" ? "done" : s.m && s.m.kind === "info" ? "info" : "alert"; size: 18; color: s.c }
    Txt { id: tx; x: 45; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 45 - bs.width - 22; text: s.m ? s.m.text : ""; font.weight: 500; font.pixelSize: 13; wrapMode: Text.Wrap; elide: Text.ElideNone }
    Row { id: bs; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 6
        Btn { visible: !!s.action; text: s.action; kind: "acc"; implicitHeight: 30; onClicked: s.acted() }
        Btn { visible: !!s.button; text: s.button; kind: s.action ? "ghost" : "solid"; implicitHeight: 30; onClicked: s.seen() } }
}
