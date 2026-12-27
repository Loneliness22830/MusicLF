import QtQuick

// Блок із підзаголовком усередині сторінки
Rectangle {
    id: b
    property string title
    property string icon
    property bool solid: false        // стоїть просто на фоні, а не в картці
    default property alias items: col.data
    width: parent ? parent.width : 0; height: col.y + col.height + 13; radius: Theme.r(13)
    color: solid && !Theme.invert ? Theme.card : "transparent"; border.width: 1; border.color: Theme.edge
    Icon { x: 14; y: 13; name: b.icon; size: 15; color: Theme.muted }
    Txt { x: 36; y: 11; text: b.title.toUpperCase(); font.pixelSize: 12; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: Theme.muted }
    Column { id: col; x: 14; y: 37; width: parent.width - 28; spacing: 7 }
}
