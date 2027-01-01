import QtQuick

// Тонкий повзунок 0…1. moved — поки тягнуть, done — коли відпустили
Item {
    id: s
    property real value: 0
    property color fill: Theme.meter
    property bool held: area.pressed
    property real at: 0
    signal moved(real v)
    signal done(real v)
    height: 18; implicitWidth: 120
    Rectangle { id:track;anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: Theme.clay?8:4; radius: Theme.r(2); color: Theme.a(Theme.text, .15)
        Loader {anchors.fill:parent;active:Theme.clay && s.visible;sourceComponent:Relief {tint:Theme.box;round:track.radius;inset:true}}
        Rectangle { height: parent.height
            gradient: Theme.pulse && s.fill == Theme.meter ? spectrum : null
            Gradient {
                id: spectrum
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.pink }
                GradientStop { position: .45; color: Theme.violet }
                GradientStop { position: 1; color: s.fill }
            }
            radius: Theme.r(2); color: s.fill; width: parent.width * Math.max(0, Math.min(1, s.held ? s.at : s.value)) } }
    Rectangle { id:thumb;visible: Theme.clay || area.containsMouse || s.held;width:Theme.clay?14:12;height:width;radius:Theme.clay?width/2:Theme.r(6);color:Theme.clay?Theme.card:Theme.text;anchors.verticalCenter:parent.verticalCenter;x:Theme.clay?Math.max(0,Math.min(s.width-width,s.width*Math.max(0,Math.min(1,s.held?s.at:s.value))-width/2)):s.width*Math.max(0,Math.min(1,s.held?s.at:s.value))-6
        Loader {anchors.fill:parent;active:Theme.clay && s.visible;sourceComponent:Relief {tint:thumb.color;round:thumb.radius;depth:1}}
    }
    MouseArea { id: area; anchors { fill: parent; leftMargin: -4; rightMargin: -4 } hoverEnabled: true; cursorShape: Qt.PointingHandCursor; preventStealing: true
        function k(e) { s.at = Math.max(0, Math.min(1, (e.x - 4) / s.width)); return s.at }
        onPressed: e => s.moved(k(e)); onPositionChanged: e => { if (pressed) s.moved(k(e)) } onReleased: e => s.done(k(e))
        onWheel: e => { const v = Math.max(0, Math.min(1, s.value + (e.angleDelta.y > 0 ? .05 : -.05))); s.moved(v); s.done(v) } }
}
