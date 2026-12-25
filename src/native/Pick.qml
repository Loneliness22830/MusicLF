import QtQuick

// Кнопка-варіант: одна з кількох, обрана — підсвічена
Rectangle {
    id: p
    property string text
    property string icon
    property string tip
    property bool on: false
    signal clicked()
    width: r.width + 24; height: 32; radius: 9
    color: on ? Theme.a(Theme.accent, Theme.dark ? .26 : .14) : ph.hovered ? Theme.mix(Theme.fill, Theme.text, .1) : Theme.fill
    border.width: 1; border.color: on ? Theme.accent : activeFocus ? Theme.link : "transparent"
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Row { id: r; anchors.centerIn: parent; spacing: 7
        Icon { visible: !!p.icon; name: p.icon; size: 15; color: p.on ? Theme.link : Theme.muted; anchors.verticalCenter: parent.verticalCenter }
        Txt { text: p.text; font.pixelSize: 13; font.weight: p.on ? 600 : 500; color: p.on ? Theme.text : Theme.text2; elide: Text.ElideNone } }
    HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: p.clicked() }
    Tip { text: p.tip; shown: ph.hovered }
}
