import QtQuick
import QtQuick.Effects

// Значок програми: стовпчики звуку або свій логотип каналу
Rectangle {
    id: g
    property real size: 36
    width: size; height: size; radius: Theme.r(size * .3); color: Theme.accent
    PulseLight { visible: !App.info.logo }
    Row { visible: !App.info.logo; anchors.centerIn: parent; spacing: g.size / 12
        Repeater { model: [9, 16, 12, 6]; Rectangle { required property int modelData; width: g.size / 12; height: modelData * g.size / 36; radius: Theme.r(width / 2); color: Theme.on; anchors.verticalCenter: parent.verticalCenter } } }
    RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: g.radius; source: App.info.logo }
}
