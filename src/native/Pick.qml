import QtQuick

// Кнопка-варіант: одна з кількох, обрана — підсвічена
Rectangle {
    id: p
    property string text
    property string icon
    property string tip
    property bool on: false
    signal clicked()
    width: r.width + 24; height: 32; radius: 0
    color: on ? Theme.pick : ph.hovered ? Theme.fill : Theme.card
    border.width: 1; border.color: activeFocus ? Theme.link : Theme.edge
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Row { id: r; anchors.centerIn: parent; spacing: 7
        Icon { visible: !!p.icon; name: p.icon; size: 15; color: p.on ? Theme.pickInk : Theme.muted; anchors.verticalCenter: parent.verticalCenter }
        Txt { text: p.text; font.family: Theme.label; font.pixelSize: 14; font.letterSpacing: .3; font.capitalization: Font.AllUppercase; font.wordSpacing: 2; color: p.on ? Theme.pickInk : Theme.text; elide: Text.ElideNone } }
    HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: p.clicked() }
    Tip { text: p.tip; shown: ph.hovered }
}
