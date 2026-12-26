import QtQuick

// Перемикач-сегменти: items — [{k, t, icon}]
Rectangle {
    id: seg
    property var items: []
    property var value
    property real cell: 30
    property bool night: Theme.dark   // на екрані очікування фон завжди темний
    readonly property color ink: night ? Theme.paper : Theme.text
    readonly property color soft: night ? Theme.ash : Theme.muted
    signal picked(var k)
    width: row.width + 2; height: cell + 2
    radius: 0; color: night ? "#0a0a0a" : Theme.card; border.color: night ? "#4a4a4a" : Theme.edge; border.width: 1
    Row {
        id: row
        x: 1; y: 1
        Repeater {
            model: seg.items
            Rectangle {
                required property var modelData
                required property int index
                readonly property bool on: modelData.k === seg.value
                width: inner.width + 24; height: seg.cell; radius: 0
                color: on ? pick : hov.hovered ? (seg.night ? "#1c1c1c" : Theme.fill) : "transparent"
                readonly property color pick: seg.night ? Theme.accent : Theme.pick
                readonly property color pickInk: seg.night ? Theme.on : Theme.pickInk
                Rectangle { visible: parent.index > 0; width: 1; height: parent.height; color: seg.border.color }
                Behavior on color { ColorAnimation { duration: 130 } }
                Row {
                    id: inner
                    anchors.centerIn: parent; spacing: 7
                    Icon { visible: !!modelData.icon; name: modelData.icon || ""; size: 15; color: on ? pickInk : hov.hovered ? seg.ink : seg.soft; anchors.verticalCenter: parent.verticalCenter }
                    Txt { visible: !!modelData.t; text: modelData.t || ""; font.family: Theme.label; font.pixelSize: 14; font.letterSpacing: .3; font.capitalization: Font.AllUppercase; font.wordSpacing: 2; color: on ? pickInk : hov.hovered ? seg.ink : seg.soft; elide: Text.ElideNone }
                }
                HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: seg.picked(modelData.k) }
                Tip { text: modelData.tip || ""; shown: hov.hovered }
            }
        }
    }
}
