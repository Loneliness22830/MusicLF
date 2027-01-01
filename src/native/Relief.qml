import QtQuick
import QtQuick.Effects

// Raised clay surfaces: static scene-graph rectangles, no Canvas, animation or
// continuous texture rendering. Balanced/eco use a bounded layer approximation;
// only high graphics on GPU enables the soft blurred shadow on large panels.
Item {
    id: relief
    objectName:"clayRelief"
    property color tint: Theme.card
    property color lower: tint
    property color stroke: "transparent"
    property real round: 14
    property real depth: 3
    property bool inset: false
    property bool elevated: true
    property bool focused: false
    readonly property bool simple: Theme.eco || Theme.lite
    readonly property real hi: Theme.dark ? .10 : .30
    readonly property real lo: Theme.dark ? .25 : .17
    readonly property color shadow: Theme.dark ? "#050d16" : "#2d4e65"
    readonly property bool blur: elevated && !inset && Theme.highDetail && !Theme.lite && GraphicsInfo.api !== GraphicsInfo.Software && width > 155 && height > 76
    Loader {
        active: relief.blur
        anchors.fill:parent
        sourceComponent: RectangularShadow {
            radius: relief.round; blur: 14; spread:-1;offset.x:2;offset.y:relief.depth+2
            color: Theme.a(relief.shadow,.31)
        }
    }
    Rectangle {
        visible:relief.elevated && !relief.inset && !relief.simple && !relief.blur
        x:1;y:relief.depth; width:parent.width+1;height:parent.height+1
        radius:relief.round; color:Theme.a(relief.shadow,.18)
    }
    Rectangle {
        visible:relief.elevated && !relief.inset && !relief.simple
        x:-1;y:-1;width:parent.width;height:parent.height;radius:relief.round
        color:Theme.a("#ffffff",Theme.dark?.08:.24)
    }
    Rectangle {
        anchors.fill:parent;radius:relief.round;color:relief.tint
        gradient:Gradient {
            GradientStop {position:0;color:relief.inset?Theme.mix(relief.tint,"#000000",relief.lo*.72):Theme.mix(relief.tint,"#ffffff",relief.hi*.8)}
            GradientStop {position:.16;color:relief.inset?Theme.mix(relief.tint,"#000000",relief.lo*.23):relief.tint}
            GradientStop {position:.82;color:relief.lower}
            GradientStop {position:1;color:relief.inset?Theme.mix(relief.lower,"#ffffff",relief.hi*.43):Theme.mix(relief.lower,"#000000",relief.lo*.65)}
        }
        border.width: relief.focused?2:1
        border.color: relief.focused ? relief.stroke : relief.stroke.a > .01 ? relief.stroke : Theme.a(relief.inset?relief.shadow:"#ffffff",Theme.dark?.12:.27)
    }
    Rectangle {
        anchors.fill:parent;anchors.margins:1
        radius:Math.max(1,relief.round-1)
        color:"transparent"; border.width:1
        border.color:Theme.a(relief.inset?relief.shadow:"#ffffff",relief.inset?.09:Theme.dark?.10:.30)
        visible:!relief.simple && !relief.focused
    }
}
