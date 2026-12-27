import QtQuick

// Етикетка: рамка й напис одного кольору
Rectangle {
    property alias text: t.text
    property color ink: Theme.muted
    property real most: 9999            // не ширше за це — решта трьома крапками
    readonly property color tone: ink == Theme.accent ? Theme.link : ink == Theme.good ? Theme.goodInk : ink == Theme.warn ? Theme.warnInk : ink == Theme.bad ? Theme.badInk : ink
    width: Math.min(most, t.implicitWidth + 12); height: 19; radius: Theme.r(6); color: Theme.invert ? "transparent" : Theme.a(tone, .16); border.width: Theme.invert ? 1 : 0; border.color: tone
    Txt { id: t; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 10); font.family: Theme.tagFont; font.weight: Theme.tagW; font.pixelSize: Theme.px(12, 11); font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws; color: parent.tone }
}
