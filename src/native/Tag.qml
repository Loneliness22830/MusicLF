import QtQuick

Rectangle {
    property alias text: t.text
    property color ink: Theme.muted
    property real most: 9999            // не ширше за це — решта трьома крапками
    width: Math.min(most, t.implicitWidth + 13); height: 19; radius: 6; color: Theme.a(ink, .18)
    Txt { id: t; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 12); font.pixelSize: 11; font.weight: 700; color: parent.ink }
}
