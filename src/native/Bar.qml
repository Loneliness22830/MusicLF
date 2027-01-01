import QtQuick

// Тонка смужка прокрутки для Flickable / ListView
Item {
    id: bar
    property Flickable view
    anchors { right: view.right; top: view.top; bottom: view.bottom; rightMargin: 1 }
    width: 10; z: 5
    visible: view.visibleArea.heightRatio < .999
    Rectangle {
        id: knob
        x: 2; width: 5; radius: Theme.r(3)
        y: bar.view.visibleArea.yPosition * bar.height
        height: Math.max(34, bar.view.visibleArea.heightRatio * bar.height)
        color: Theme.text; opacity: drag.pressed ? .9 : drag.containsMouse ? .7 : bar.view.moving ? .5 : .3
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 160 } }
    }
    MouseArea {
        id: drag
        anchors.fill: parent; hoverEnabled: true; preventStealing: true
        property real grab: 0
        function to(y) { const span = bar.height - knob.height; if (span > 0) bar.view.contentY = bar.view.originY + Math.max(0, Math.min(1, y / span)) * (bar.view.contentHeight - bar.view.height) }
        onPressed: e => { grab = e.y >= knob.y && e.y <= knob.y + knob.height ? e.y - knob.y : knob.height / 2; to(e.y - grab) }
        onPositionChanged: e => { if (pressed) to(e.y - grab) }
    }
}
