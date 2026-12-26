import QtQuick

// Заголовок сторінки: «←», назва, під нею — пояснення
Item {
    id: h
    property string title
    property string sub
    default property alias extra: right.data
    width: parent ? parent.width : 0; height: 74
    Rectangle {
        id: bk
        width: 36; height: 36; radius: 0; y: 1; visible: App.hist.length > 0
        color: bh.hovered ? Theme.accent : Theme.card; border.color: Theme.edge
        Icon { anchors.centerIn: parent; name: "back"; size: 17; weight: 2.2; color: bh.hovered ? Theme.on : Theme.text }
        HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: App.back() }
        Tip { text: "Назад: " + App.name(App.hist[App.hist.length - 1] || ""); shown: bh.hovered }
    }
    Txt { x: bk.visible ? 52 : 0; y: -4; height: 46; text: h.title; font.pixelSize: 48; font.family: Theme.head; font.capitalization: Font.AllUppercase; font.wordSpacing: 2 }
    Txt { y: 46; text: h.sub; font.pixelSize: 13; color: Theme.muted; width: parent.width - right.width - 20 }
    Row { id: right; anchors.right: parent.right; y: 2; spacing: 8 }
}
