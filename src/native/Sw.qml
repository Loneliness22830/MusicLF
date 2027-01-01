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
        id:track
        width: 38; height: 22; radius: Theme.r(11); anchors.verticalCenter: parent.verticalCenter
        color: w.on ? Theme.accent : Theme.invert ? Theme.card : Theme.a(Theme.text, Theme.dark ? .2 : .3); border.width: w.activeFocus ? 2 : Theme.invert ? 1 : 0; border.color: w.activeFocus ? Theme.link : Theme.edge
        Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 130 } }
        Loader {anchors.fill:parent;active:Theme.clay && w.visible;sourceComponent:Relief {tint:track.color;round:track.radius;inset:true;stroke:track.border.color;focused:w.activeFocus}}
        Rectangle { id:knob; y: 3; x: w.on ? 19 : 3; width: 16; height: 16; radius: Theme.r(8); color: w.on ? Theme.on : Theme.invert ? Theme.text : "#ffffff"; Behavior on x { enabled: Theme.motion; NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
            Loader {anchors.fill:parent;active:Theme.clay && w.visible;sourceComponent:Relief {tint:knob.color;round:knob.radius;depth:1}}
        }
    }
    Txt { id: lb; x: 48; height: parent.height; text: w.text; font.pixelSize: 13; elide: Text.ElideNone }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: w.toggled(!w.on) }
}
