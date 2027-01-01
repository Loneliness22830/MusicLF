import QtQuick

// Кнопка-варіант: одна з кількох, обрана — підсвічена
Rectangle {
    id: p
    property string text
    property string icon
    property string tip
    property bool on: false
    signal clicked()
    width: r.width + 24; height: 32; radius: Theme.r(9)
    color: on ? Theme.pick : ph.hovered ? (Theme.invert ? Theme.fill : Theme.mix(Theme.btn, Theme.text, .1)) : Theme.btn
    border.width: 1; border.color: activeFocus ? Theme.link : on ? "transparent" : Theme.btnEdge
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Loader {anchors.fill:parent;active:Theme.clay && p.visible;sourceComponent:Relief {tint:p.color;round:p.radius;stroke:p.border.color;inset:tap.pressed;depth:2;focused:p.activeFocus}}
    Row { id: r; anchors.centerIn: parent; spacing: 7
        Icon { visible: !!p.icon; name: p.icon; size: 15; color: p.on ? Theme.pickInk : Theme.muted; anchors.verticalCenter: parent.verticalCenter }
        Txt { text: p.text; font.family: Theme.label; font.weight: Theme.lw; font.pixelSize: Theme.px(14, 13); font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws; color: p.on ? Theme.pickInk : Theme.text; elide: Text.ElideNone } }
    HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
    TapHandler { id:tap;onTapped: p.clicked() }
    Tip { text: p.tip; shown: ph.hovered }
}
