import QtQuick

// Idle: scheduled-track waveform and countdown. While the deck plays: real circular equalizer.
Item {
    id: c
    objectName: "musicCrown"
    property var g
    property string shown
    property real grow: 0
    x: g.cx-width/2; y: g.cy-height/2; width: g.radius*3.04; height: width
    visible: !g.flat && (grow>0 || g.musicMix>.002)
    readonly property bool gpu: GraphicsInfo.api !== GraphicsInfo.Software && fx.status !== ShaderEffect.Error
    readonly property real liveMix: g.musicMix
    readonly property var liveBands: g.musicBands
    function band4(i) { const b=g.musicBands; return Qt.vector4d(b[i],b[i+1],b[i+2],b[i+3]) }
    Image { id: img; visible: false; source: c.shown; smooth: false; cache: false }
    ShaderEffect {
        id: fx; anchors.fill: parent; visible: c.gpu
        property variant tWave: img
        property real uSize: width
        property real uR: c.g.radius
        property real uT: c.g.decorMotion?c.g.t:0
        property real uPart: c.g.part
        property real uHit: c.g.decorMotion?Math.min(99,c.g.t-c.g.burst):99
        property real uGrow: Math.max(c.grow,c.g.musicMix)
        property real uMusic: c.g.musicMix
        property vector4d uB0: c.band4(0)
        property vector4d uB1: c.band4(4)
        property vector4d uB2: c.band4(8)
        property vector4d uB3: c.band4(12)
        property vector4d uB4: c.band4(16)
        property vector4d uB5: c.band4(20)
        property real uOn: c.g.alive?1:0
        property real uPx: 1/Screen.devicePixelRatio
        property color uAcc: Theme.mix(Theme.nightAccent,Theme.globeMid,.16)
        property color uAcc2: Theme.mix(Theme.nightAccent2,Theme.globeMid,.16)
        property color uOff: Theme.look==="brut"?"#4d4d4a":Theme.nightTone
        property real uSoft: Theme.look==="brut"?0:1
        fragmentShader: "crown.frag.qsb"
        Behavior on uOn { NumberAnimation { duration: Theme.motion?500:0 } }
    }
    // On software/unsupported graphics, draw only the live ring with fewer bars.
    // The planet remains usable even if the shader cannot be compiled on that GPU.
    Canvas {
        id: fallback
        objectName: "musicCrownFallback"
        anchors.fill: parent
        visible: !c.gpu && c.g.musicMix>.002
        readonly property var bands: c.g.musicBands
        readonly property real blend: c.g.musicMix
        readonly property real radius: c.g.radius
        readonly property color accent: Theme.mix(Theme.nightAccent,Theme.globeMid,.16)
        readonly property color accent2: Theme.mix(Theme.nightAccent2,Theme.globeMid,.16)
        onBandsChanged: if(visible)requestPaint()
        onBlendChanged: if(visible)requestPaint()
        onRadiusChanged: if(visible)requestPaint()
        onAccentChanged: if(visible)requestPaint()
        onVisibleChanged: if(visible)requestPaint()
        onPaint: {
            const p=getContext("2d");p.reset()
            const N=Theme.eco?48:Theme.highDetail?120:80, tau=2*Math.PI, cx=width/2,cy=height/2
            p.lineCap="round"; p.lineWidth=Math.max(1.5,radius*.011)
            for(let i=0;i<N;i++){
                const a=(i+.5)*tau/N,q=(1-Math.abs(2*((i+.5)/N*2%1)-1))*23
                const lo=Math.floor(q),b=lo===23?bands[23]:bands[lo]+(bands[lo+1]-bands[lo])*(q-lo)
                const r0=radius*1.09,r1=r0+radius*(.024+.24*Math.max(0,Math.min(1,b)))*blend
                const si=Math.sin(a),co=Math.cos(a)
                p.strokeStyle=i<N/2?accent:accent2;p.globalAlpha=(.50+.45*b)*blend
                p.beginPath();p.moveTo(cx+r0*si,cy-r0*co);p.lineTo(cx+r1*si,cy-r1*co);p.stroke()
            }
        }
    }
    readonly property string want: g.wave
    onWantChanged: if(want && want!==shown) swap.restart()
    Component.onCompleted: if(want) swap.restart()
    SequentialAnimation { id: swap
        NumberAnimation { target:c; property:"grow"; to:0; duration:Theme.motion&&c.grow>0?350:0; easing.type:Easing.InCubic }
        ScriptAction { script:c.shown=c.want }
        NumberAnimation { target:c; property:"grow"; to:1; duration:Theme.motion?1100:0; easing.type:Easing.OutBack }
    }
}
