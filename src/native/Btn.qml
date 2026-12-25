import QtQuick

// Кнопка: kind — "solid", "acc" (головна), "ghost", "red", "redfill"
Rectangle {
    id: b
    property string text
    property string icon
    property string kind: "solid"
    property string tip
    property real pad: 12
    property bool busy: false
    signal clicked()
    readonly property color ink: kind === "acc" ? Theme.on : kind === "redfill" ? "#ffffff" : kind === "red" ? Theme.bad : kind === "ghost" && !area.containsMouse ? Theme.muted : Theme.text
    implicitWidth: text ? row.width + pad * 2 : 36
    implicitHeight: 32
    radius: 9
    opacity: enabled ? 1 : .4
    color: kind === "acc" ? (area.containsMouse ? Qt.lighter(Theme.accent, 1.14) : Theme.accent)
         : kind === "redfill" ? (area.containsMouse ? "#d63c41" : "#e5484d")
         : kind === "red" ? (area.containsMouse ? Theme.a(Theme.bad, .15) : "transparent")
         : kind === "ghost" ? (area.containsMouse ? Theme.fill : "transparent")
         : area.containsMouse ? Theme.mix(Theme.fill, Theme.text, .1) : Theme.fill
    border.width: activeFocus ? 2 : 0
    border.color: Theme.link
    Behavior on color { ColorAnimation { duration: 110 } }
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Accessible.role: Accessible.Button
    Accessible.name: text || tip
    Row {
        id: row
        anchors.centerIn: parent; spacing: 7
        Icon { visible: !!b.icon; name: b.icon; color: b.ink; size: 16; anchors.verticalCenter: parent.verticalCenter }
        Txt { visible: !!b.text; text: b.text; color: b.ink; font.pixelSize: 13; font.weight: b.kind === "acc" || b.kind === "redfill" ? 600 : 500; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideNone }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
    Tip { text: b.tip; shown: area.containsMouse }
}
