import QtQuick
import QtQuick.Effects

// Картка. Рамка, тінь, неон чи скло — як велить стиль
Rectangle {
    id: card
    property color from: Theme.card
    property color to: from == Theme.card ? Theme.card2 : from
    property alias edge: card.border.color
    readonly property bool flat: from == to
    radius: Theme.r(13); color: from; border.width: 1; border.color: Theme.edge
    gradient: flat ? null : grad
    Gradient { id: grad; GradientStop { position: 0; color: card.from } GradientStop { position: 1; color: card.to } }

    Loader { anchors.fill:parent; active:Theme.clay && card.visible; sourceComponent: Relief {tint:card.from;lower:card.to;round:card.radius;stroke:card.edge;depth:4;focused:card.border.width>1} }
    Loader { anchors.fill: parent; z: -1; active: Theme.deco === "shadow" && !Theme.lite && !Theme.eco && card.visible
        sourceComponent: RectangularShadow { radius: card.radius; blur: 22; spread: -2; offset.y: 7; color: Qt.rgba(0, .05, .14, Theme.dark ? .5 : .2) } }
    // неон: світіння навколо, яскраві куточки
    Loader { anchors.fill: parent; z: -1; active: Theme.deco === "glow" && !Theme.lite && !Theme.eco && card.visible
        sourceComponent: RectangularShadow { radius: card.radius; blur: 16; spread: -3; color: Theme.a(Theme.accent, Theme.dark ? .2 : .16) } }
    Loader { anchors.fill: parent; active: Theme.deco === "glow" && card.visible && card.width > 90 && card.height > 60
        sourceComponent: Item {
            component Beam: Rectangle { property bool side: false; width: side ? 1.5 : 46; height: side ? 26 : 1.5
                gradient: Gradient { orientation: side ? Gradient.Vertical : Gradient.Horizontal; GradientStop { position: 0; color: "transparent" } GradientStop { position: .5; color: Theme.accent } GradientStop { position: 1; color: "transparent" } } }
            Beam { x: card.radius } Beam { side: true; y: card.radius }
            Beam { x: parent.width - width - card.radius; y: parent.height - height } Beam { side: true; x: parent.width - width; y: parent.height - height - card.radius } } }
    // Короткий відблиск на верхній грані великих панелей.
    Loader {
        active: Theme.pulse && !Theme.lite && !Theme.eco && card.visible && card.width > 190 && card.height > 86
        x: card.radius; width: Math.min(310, card.width - 2*card.radius); height: 1
        sourceComponent: Rectangle {
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: .28; color: Theme.a(Theme.violet, .83) }
                GradientStop { position: .66; color: Theme.a(Theme.pink, .38) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
    }
    // скло: світлий відблиск угорі
    Loader { anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: card.radius; rightMargin: card.radius } height: 1; active: Theme.deco === "glass" && card.visible
        sourceComponent: Rectangle { gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "transparent" } GradientStop { position: .3; color: "#ccffffff" } GradientStop { position: 1; color: "transparent" } } } }
}
