import QtQuick

// Перемикач «так / ні» з підписом
Item {
    id: w
    property bool on: false
    property string text
    signal toggled(bool on)
    width: 46 + lb.implicitWidth; height: 30
    activeFocusOnTab: true
    Keys.onSpacePressed: w.toggled(!w.on)
    Rectangle {
        width: 38; height: 22; radius: 0; anchors.verticalCenter: parent.verticalCenter
        color: w.on ? Theme.accent : Theme.card; border.width: w.activeFocus ? 2 : 1; border.color: w.activeFocus ? Theme.link : Theme.edge
        Behavior on color { ColorAnimation { duration: 130 } }
        Rectangle { y: 3; x: w.on ? 19 : 3; width: 16; height: 16; radius: 0; color: w.on ? Theme.on : Theme.text; Behavior on x { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } } }
    }
    Txt { id: lb; x: 48; height: parent.height; text: w.text; font.pixelSize: 13; elide: Text.ElideNone }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: w.toggled(!w.on) }
}
