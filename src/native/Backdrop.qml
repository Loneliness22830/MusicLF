import QtQuick

// Фон вікна: у кожного стилю свій. Малюється відеокартою один раз і лежить готовим, тож нічого не займає.
Item {
    id: b
    property int mode: Theme.back
    ShaderEffect {
        anchors.fill: parent; visible: b.mode > 0 && !Theme.lite && status !== ShaderEffect.Error
        property real uMode: b.mode
        property real uDark: Theme.dark ? 1 : 0
        property vector2d uRes: Qt.vector2d(width, height)
        property color uBg: Theme.bg
        property color uA: Theme.accent
        property color uB: Theme.accent2
        fragmentShader: "back.frag.qsb"
        layer.enabled: true
    }
    // бруталізм: хрестик у кутку, як на плакаті
    Item { visible: Theme.look === "brut"; anchors { right: parent.right; top: parent.top; margins: 9 } width: 13; height: 13; opacity: .55
        Rectangle { anchors.centerIn: parent; width: 13; height: 1; color: Theme.text } Rectangle { anchors.centerIn: parent; width: 1; height: 13; color: Theme.text } }
}
