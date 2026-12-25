import QtQuick

// Перемикач-сегменти: items — [{k, t, icon}]
Rectangle {
    id: seg
    property var items: []
    property var value
    property real cell: 30
    property bool night: Theme.dark   // на екрані очікування фон завжди темний
    readonly property color ink: night ? "#ffffff" : Theme.text
    readonly property color soft: night ? "#8d96ab" : Theme.muted
    signal picked(var k)
    width: row.width + 2; height: cell + 2
    radius: 9; color: night ? "#161f32" : Theme.mix(Theme.card, Theme.fill, .6); border.color: night ? "#2d3b57" : Theme.line; border.width: 1
    Row {
        id: row
        x: 1; y: 1
        Repeater {
            model: seg.items
            Rectangle {
                required property var modelData
                readonly property bool on: modelData.k === seg.value
                width: inner.width + 24; height: seg.cell; radius: 8
                color: on ? Theme.accent : "transparent"
                Behavior on color { ColorAnimation { duration: 130 } }
                Row {
                    id: inner
                    anchors.centerIn: parent; spacing: 7
                    Icon { visible: !!modelData.icon; name: modelData.icon || ""; size: 15; color: on ? Theme.on : hov.hovered ? seg.ink : seg.soft; anchors.verticalCenter: parent.verticalCenter }
                    Txt { visible: !!modelData.t; text: modelData.t || ""; font.pixelSize: 13; font.weight: on ? 600 : 500; color: on ? Theme.on : hov.hovered ? seg.ink : seg.soft; elide: Text.ElideNone }
                }
                HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: seg.picked(modelData.k) }
                Tip { text: modelData.tip || ""; shown: hov.hovered }
            }
        }
    }
}
