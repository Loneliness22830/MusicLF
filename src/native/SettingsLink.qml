import QtQuick

// Спільна поведінка рядків меню, вкладок і посилань на параметри.
Rectangle {
    id: link
    property string label
    property bool selected: false
    signal follow()
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.onPressAction: follow()
    Keys.onReturnPressed: follow()
    Keys.onEnterPressed: follow()
    Keys.onSpacePressed: follow()
    color: selected ? Theme.pick : hover.hovered ? Theme.fill : "transparent"
    border.width: activeFocus ? 2 : 0
    border.color: Theme.link
    radius: Theme.r(10)
    readonly property color ink: selected ? Theme.pickInk : Theme.text
    readonly property color muted: selected ? Theme.a(Theme.pickInk, .82) : Theme.muted
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: link.follow() }
}
