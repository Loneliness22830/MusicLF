import QtQuick
import QtQuick.Effects

// Кнопка: kind — "solid", "acc" (головна), "ghost", "red", "redfill". При наведенні кольори міняються місцями.
Rectangle {
    id: b
    property string text
    property string icon
    property string kind: "solid"
    property string tip
    property real pad: 13
    property bool busy: false
    signal clicked()
    readonly property bool hot: area.containsMouse && enabled
    readonly property bool inv: hot && Theme.invert        // бруталізм: під мишкою кольори міняються місцями
    readonly property color ink: kind === "acc" ? (!enabled ? Theme.text : inv ? Theme.bg : Theme.on) : kind === "redfill" ? (inv ? Theme.badInk : "#ffffff") : kind === "red" ? (inv ? "#ffffff" : Theme.badInk)
                               : kind === "ghost" ? (hot ? Theme.text : Theme.muted) : inv ? Theme.bg : Theme.text
    implicitWidth: text ? row.width + pad * 2 : 36
    implicitHeight: 32
    opacity: enabled ? 1 : .45
    radius: Theme.r(9)
    color: kind === "acc" ? (!enabled ? Theme.fill : inv ? Theme.text : hot ? Qt.lighter(Theme.accent, 1.14) : Theme.accent)
         : kind === "redfill" ? (inv ? "transparent" : hot ? Qt.lighter(Theme.danger, 1.15) : Theme.danger)
         : kind === "red" ? (inv ? Theme.danger : hot ? Theme.a(Theme.bad, .15) : "transparent")
         : kind === "ghost" ? (hot ? Theme.fill : "transparent")
         : inv ? Theme.text : hot ? Theme.mix(Theme.btn, Theme.text, .1) : Theme.btn
    border.width: activeFocus ? 2 : kind === "ghost" ? 0 : 1
    border.color: activeFocus ? Theme.link : kind === "redfill" ? Theme.danger : kind === "red" ? (Theme.invert ? Theme.badInk : Theme.a(Theme.badInk, .45)) : kind === "acc" ? (Theme.invert && !Theme.dark ? Theme.edge : "transparent") : Theme.btnEdge
    // Рухається вміст, зона натискання лишається на місці.
    Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 120 } }
    Behavior on color { enabled: Theme.motion && !Theme.invert; ColorAnimation { duration: 110 } }
    Loader { anchors.fill: parent; z: -1; active: Theme.deco === "glow" && !Theme.lite && b.kind === "acc" && b.enabled && b.visible; sourceComponent: RectangularShadow { radius: b.radius; blur: 14; color: Theme.a(Theme.accent, .45) } }
    Loader {anchors.fill:parent;active:Theme.clay && b.visible && (b.kind==="solid" || b.kind==="acc" || b.kind==="redfill" || (b.kind==="ghost" && b.hot))
        sourceComponent:Relief {tint:b.color;lower:b.color;round:b.radius;stroke:b.border.color;inset:area.pressed;depth:2;focused:b.activeFocus}}
    PulseLight { visible: b.kind === "acc" && b.enabled; anchors.margins: b.activeFocus ? 2 : 0; hot: b.hot }
    activeFocusOnTab: true
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Accessible.role: Accessible.Button
    Accessible.name: text || tip
    Row {
        id: row
        scale: area.pressed ? .94 : b.hot && !b.text ? 1.09 : 1
        Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: area.pressed ? 65 : 135; easing.type: Easing.OutCubic } }
        anchors.centerIn: parent; spacing: 7
        Icon { visible: !!b.icon; name: b.icon; color: b.ink; size: 16; weight: Theme.invert ? 2 : 1.7; anchors.verticalCenter: parent.verticalCenter }
        Txt { visible: !!b.text; text: b.text; color: b.ink; font.family: Theme.label; font.weight: Theme.lw; font.pixelSize: Theme.px(14, 13); font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideNone }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
    Tip { text: b.tip; shown: area.containsMouse }
}
