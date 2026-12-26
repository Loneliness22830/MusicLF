import QtQuick

// Кнопка: kind — "solid", "acc" (головна), "ghost", "red", "redfill". При наведенні кольори міняються місцями.
Rectangle {
    id: b
    property string text
    property string icon
    property string kind: "solid"
    property string tip
    property real pad: 13
    property bool busy: false
    signal clicked()
    readonly property bool hot: area.containsMouse && enabled
    readonly property color ink: kind === "acc" ? (!enabled ? Theme.text : hot ? Theme.bg : Theme.on) : kind === "redfill" ? (hot ? Theme.badInk : "#ffffff") : kind === "red" ? (hot ? "#ffffff" : Theme.badInk)
                               : kind === "ghost" ? (hot ? Theme.text : Theme.muted) : hot ? Theme.bg : Theme.text
    implicitWidth: text ? row.width + pad * 2 : 36
    implicitHeight: 32
    opacity: enabled ? 1 : .45
    color: kind === "acc" ? (!enabled ? Theme.fill : hot ? Theme.text : Theme.accent)
         : kind === "redfill" ? (hot ? "transparent" : "#cf1f12")
         : kind === "red" ? (hot ? "#cf1f12" : "transparent")
         : kind === "ghost" ? (hot ? Theme.fill : "transparent")
         : hot ? Theme.text : Theme.card
    border.width: activeFocus ? 2 : kind === "ghost" ? 0 : 1
    border.color: activeFocus ? Theme.link : kind === "redfill" ? "#cf1f12" : kind === "red" ? Theme.badInk : kind === "acc" && Theme.dark ? "transparent" : Theme.edge
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Accessible.role: Accessible.Button
    Accessible.name: text || tip
    Row {
        id: row
        anchors.centerIn: parent; spacing: 7
        Icon { visible: !!b.icon; name: b.icon; color: b.ink; size: 16; weight: 2; anchors.verticalCenter: parent.verticalCenter }
        Txt { visible: !!b.text; text: b.text; color: b.ink; font.family: Theme.label; font.pixelSize: 14; font.letterSpacing: .3; font.capitalization: Font.AllUppercase; font.wordSpacing: 2; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideNone }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
    Tip { text: b.tip; shown: area.containsMouse }
}
