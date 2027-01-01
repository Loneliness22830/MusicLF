import QtQuick

// Вхід без зміни розмітки. При швидкому перемиканні попередній рух скасовується.
ParallelAnimation {
    id: reveal
    required property Item panel
    property Translate offset: Translate {}
    property int ms: 180
    readonly property bool allowed: Theme.motion && backend.shown
    onAllowedChanged: if (!allowed && running) complete()
    function play(dx, dy) {
        stop()
        offset.x = allowed ? dx : 0
        offset.y = allowed ? dy : 0
        panel.opacity = allowed ? .45 : 1
        if (allowed) start()
    }
    NumberAnimation { target: reveal.panel; property: "opacity"; to: 1; duration: reveal.ms*.86; easing.type: Easing.OutQuad }
    NumberAnimation { target: reveal.offset; properties: "x,y"; to: 0; duration: reveal.ms; easing.type: Easing.OutCubic }
}
