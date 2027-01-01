import QtQuick

// Рядок вводу
Rectangle {
    id: f
    property alias text: input.text
    property alias input: input
    property string hint
    property string icon
    property bool secret: false
    signal accepted()
    signal edited(string text)
    implicitWidth: 200; implicitHeight: 32; radius: Theme.r(9)
    Behavior on border.color { enabled: Theme.motion; ColorAnimation { duration: 125 } }
    color: Theme.field
    border.width: input.activeFocus ? 2 : 1
    border.color: input.activeFocus ? Theme.link : Theme.invert ? Theme.edge : Theme.line
    Loader {anchors.fill:parent;active:Theme.clay && f.visible;sourceComponent:Relief {tint:f.color;round:f.radius;stroke:f.border.color;inset:true;focused:input.activeFocus}}
    Icon { id: ic; visible: !!f.icon; name: f.icon; size: 15; color: Theme.muted; x: 11; anchors.verticalCenter: parent.verticalCenter }
    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: input.forceActiveFocus() }      // край поля й значок теж ставлять курсор
    TextInput {
        id: input
        anchors { fill: parent; leftMargin: f.icon ? 34 : 11; rightMargin: 11 }
        verticalAlignment: TextInput.AlignVCenter; clip: true
        color: Theme.text; font.family: Theme.font; font.pixelSize: 13
        selectionColor: Theme.accent; selectedTextColor: Theme.on; selectByMouse: true
        echoMode: f.secret ? TextInput.Password : TextInput.Normal
        onAccepted: f.accepted()
        onTextEdited: f.edited(text)
        HoverHandler { cursorShape: Qt.IBeamCursor }
    }
    Txt { visible: !input.text && !input.preeditText; anchors.fill: input; text: f.hint; color: Theme.muted; font.pixelSize: 13 }
}
