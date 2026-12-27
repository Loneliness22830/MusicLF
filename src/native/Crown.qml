import QtQuick

// Звукова корона навколо планети: хвиля наступної пісні; засвічено стільки, скільки лишилось до поста (малює відеокарта)
ShaderEffect {
    id: c
    property var g
    property string shown                    // хвиля, яку вже показуємо; нова виростає замість неї
    property real grow: 0
    x: g.cx - width / 2; y: g.cy - height / 2; width: g.radius * 3.04; height: width; visible: !g.flat && grow > 0
    property variant tWave: img
    property real uSize: width
    property real uR: g.radius
    property real uT: g.still ? 0 : g.t
    property real uPart: g.part
    property real uHit: g.still ? 99 : Math.min(99, g.t - g.burst)
    property real uGrow: grow
    property real uOn: g.alive ? 1 : 0
    property real uPx: 1 / Screen.devicePixelRatio
    property color uAcc: Theme.nightAccent
    property color uOff: Theme.look === "brut" ? "#4d4d4a" : Theme.nightTone
    property real uSoft: Theme.look === "brut" ? 0 : 1
    fragmentShader: "crown.frag.qsb"
    Behavior on uOn { NumberAnimation { duration: Theme.motion ? 500 : 0 } }
    Image { id: img; visible: false; source: c.shown; smooth: false; cache: false }
    readonly property string want: g.wave
    onWantChanged: if (want && want !== shown) swap.restart()
    Component.onCompleted: if (want) swap.restart()
    SequentialAnimation { id: swap
        NumberAnimation { target: c; property: "grow"; to: 0; duration: Theme.motion && c.grow > 0 ? 350 : 0; easing.type: Easing.InCubic }
        ScriptAction { script: c.shown = c.want }
        NumberAnimation { target: c; property: "grow"; to: 1; duration: Theme.motion ? 1100 : 0; easing.type: Easing.OutBack } }
}
