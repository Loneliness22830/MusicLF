import QtQuick
import QtQuick.Effects

// Кольорова заливка для основної дії. Власний акцент лишається суцільним.
Loader {
    id: light
    property bool hot: false
    anchors.fill: parent
    active: visible && Theme.pulse
    sourceComponent: Rectangle {
        radius: light.parent.radius
        color: Theme.accent
        gradient: Theme.c.own ? null : spectrum
        Gradient {
            id: spectrum
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: light.hot ? "#8550ff" : Theme.c.pulseStart }
            GradientStop { position: 1; color: light.hot ? "#bf2aaa" : Theme.c.pulseEnd }
        }
        border.color: Theme.a("#ffffff", light.hot ? .48 : .2)
        Loader {
            anchors.fill: parent; z: -1; active: !Theme.lite
            sourceComponent: RectangularShadow {
                radius: light.parent.radius; blur: light.hot ? 21 : 15; spread: -2
                color: Theme.a(Theme.accent, light.hot ? .78 : Theme.dark ? .5 : .29)
            }
        }
    }
}
