import QtQuick

Rectangle {
    color: Theme.bg
    property int wait: 0
    onActiveFocusChanged: if (activeFocus) pin.input.forceActiveFocus()
    function go() {
        if (wait > 0 || !pin.text) return
        App.call("app", {op: "pin", pin: pin.text}, r => {
            pin.text = ""
            if (r.open) root.locked = false
            else { wait = r.wait || 0; err.text = r.text; shake.restart() }
        })
    }
    Timer { running: wait > 0; interval: 1000; repeat: true; onTriggered: { wait--; err.text = wait > 0 ? "Забагато спроб. Зачекай " + wait + " с" : "" } }
    Column {
        id: box
        anchors.centerIn: parent; spacing: 16; width: 280
        Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "lock"; size: 34; color: Theme.accent }
        Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Введи PIN"; font.pixelSize: 22; font.weight: 600 }
        Field { id: pin; width: parent.width; implicitHeight: 46; secret: true; input.horizontalAlignment: TextInput.AlignHCenter; input.font.pixelSize: 20; enabled: wait <= 0; onAccepted: go() }
        Btn { width: parent.width; implicitHeight: 42; text: "Розблокувати"; kind: "acc"; enabled: wait <= 0 && pin.text.length > 0; onClicked: go() }
        Txt { id: err; width: parent.width; height: 18; horizontalAlignment: Text.AlignHCenter; color: Theme.bad; font.pixelSize: 13 }
    }
    SequentialAnimation { id: shake; loops: 2; NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 8; duration: 50 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: -8; duration: 60 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 } }
}
