import QtQuick

// Картка сторінки: заголовок ліворуч, примітка праворуч, під ними — вміст
Item {
    id: pn
    property string title
    property string note
    property color noteInk: Theme.muted
    property real gap: 9
    default property alias items: pc.data
    property alias head: hd.data          // кнопки в шапці замість примітки
    width: parent ? parent.width : 0; height: pc.y + pc.height + 18
    Card { anchors.fill: parent; radius: Theme.r(16) }
    Txt { id: pt; x: 20; y: 15; width: parent.width - 40 - Math.max(hd.width, nt.visible ? nt.implicitWidth : 0); text: pn.title; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(21, 15); visible: !!text }
    Txt { id: nt; anchors { right: parent.right; rightMargin: 20; baseline: pt.baseline } text: pn.note; color: pn.noteInk; font.pixelSize: 13; visible: !!text }
    Row { id: hd; anchors { right: parent.right; rightMargin: 12 } y: 9; spacing: 5; z: 2 }
    Column { id: pc; x: 20; y: pn.title ? 49 : 18; width: parent.width - 40; spacing: pn.gap }
}
