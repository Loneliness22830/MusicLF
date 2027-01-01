import QtQuick

// Перемикач-сегменти: items — [{k, t, icon}]
Rectangle {
    id: seg
    property var items: []
    property var value
    property real cell: 30
    property bool dusk: false          // стоїть на екрані очікування
    property bool night: Theme.dark || dusk   // на екрані очікування фон завжди темний
    readonly property color ink: dusk ? Theme.paper : Theme.text
    readonly property color soft: dusk ? Theme.ash : Theme.muted
    signal picked(var k)
    width: row.width + 2; height: cell + 2
    radius: Theme.r(9); color: night && dusk ? Theme.nightCard : Theme.btn; border.color: night && dusk ? Theme.nightEdge : Theme.invert ? Theme.edge : Theme.line; border.width: 1
    Loader {anchors.fill:parent;active:Theme.clay && seg.visible && !seg.dusk;sourceComponent:Relief {tint:seg.color;round:seg.radius;stroke:seg.border.color;inset:true}}
    Row {
        id: row
        x: 1; y: 1
        Repeater {
            model: seg.items
            Rectangle {
                id:segment
                required property var modelData
                required property int index
                readonly property bool on: modelData.k === seg.value
                width: inner.width + 24; height: seg.cell; radius: Theme.r(8)
                color: on ? pick : hov.hovered ? (seg.dusk ? Theme.coal : Theme.a(Theme.text, .07)) : "transparent"
                readonly property color pick: seg.dusk ? Theme.nightAccent : Theme.pick
                readonly property color pickInk: seg.dusk ? Theme.ink(Theme.nightAccent) : Theme.pickInk
                Rectangle { visible: Theme.invert && parent.index > 0; width: 1; height: parent.height; color: seg.border.color }
                Loader {anchors.fill:parent;active:Theme.clay && segment.visible && segment.on && !seg.dusk;sourceComponent:Relief {tint:segment.color;round:segment.radius;depth:1;inset:hit.pressed}}
                PulseLight { visible: parent.on && !seg.dusk; hot: hov.hovered }
                Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 130 } }
                Row {
                    id: inner
                    scale: hit.pressed ? .94 : 1
                    Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 105; easing.type: Easing.OutQuad } }
                    anchors.centerIn: parent; spacing: 7
                    Icon { visible: !!modelData.icon; name: modelData.icon || ""; size: 15; color: on ? pickInk : hov.hovered ? seg.ink : seg.soft; anchors.verticalCenter: parent.verticalCenter }
                    Txt { visible: !!modelData.t; text: modelData.t || ""; font.family: Theme.label; font.weight: Theme.lw; font.pixelSize: Theme.px(14, 13); font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws; color: on ? pickInk : hov.hovered ? seg.ink : seg.soft; elide: Text.ElideNone }
                }
                HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
                TapHandler { id: hit; onTapped: seg.picked(modelData.k) }
                Tip { text: modelData.tip || ""; shown: hov.hovered }
            }
        }
    }
}
