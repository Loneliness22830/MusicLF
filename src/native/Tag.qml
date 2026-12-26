import QtQuick

// Етикетка: рамка й напис одного кольору
Rectangle {
    property alias text: t.text
    property color ink: Theme.muted
    property real most: 9999            // не ширше за це — решта трьома крапками
    readonly property color tone: ink == Theme.accent ? Theme.link : ink == Theme.good ? Theme.goodInk : ink == Theme.warn ? Theme.warnInk : ink == Theme.bad ? Theme.badInk : ink
    width: Math.min(most, t.implicitWidth + 12); height: 19; color: "transparent"; border.width: 1; border.color: tone
    Txt { id: t; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 10); font.family: Theme.label; font.pixelSize: 12; font.letterSpacing: .3; font.capitalization: Font.AllUppercase; font.wordSpacing: 2; color: parent.tone }
}
