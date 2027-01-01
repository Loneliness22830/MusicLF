import QtQuick

// Стрічки: статичні на решті сторінок, на плеєрі реагують на справжні аудіобуфери.
Loader {
    id: wave
    property bool hollow: false
    property bool preview: false
    property bool reactive: false
    objectName: reactive ? "musicPulseWave" : ""
    active: visible && (preview || (Theme.pulse && !Theme.lite)) && width > 1 && height > 1
    sourceComponent: Canvas {
        readonly property bool bright: wave.preview || Theme.dark
        readonly property bool hollow: wave.hollow
        objectName: "pulseWaveCanvas"
        readonly property bool listening: wave.reactive && Theme.motion && !Theme.lite && backend.shown
        property real amp: 0
        property real bass: 0
        property real mid: 0
        property real high: 0
        property real phase: 0
        onListeningChanged: {
            if (!listening) { amp = 0; bass = 0; mid = 0; high = 0; phase = 0 }
            requestPaint()
        }
        function smooth(a, b) { return a + (b-a)*(b>a ? .58 : .20) }
        Timer {
            interval: 40; running: parent.listening && wave.visible; repeat: true
            onTriggered: {
                const c = parent, v = backend.waveLevels()
                if (Math.max(c.amp, c.bass, c.mid, c.high, v[0], v[1], v[2], v[3]) < .002) {
                    if (c.amp || c.bass || c.mid || c.high) { c.amp=0; c.bass=0; c.mid=0; c.high=0; c.requestPaint() }
                    return
                }
                c.amp = c.smooth(c.amp, v[0]); c.bass = c.smooth(c.bass, v[1])
                c.mid = c.smooth(c.mid, v[2]); c.high = c.smooth(c.high, v[3])
                if (c.amp > .002) c.phase = (c.phase + .16*c.amp + .19*c.bass) % (Math.PI*2)
                c.requestPaint()
            }
        }
        onHollowChanged: requestPaint()
        onBrightChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const ramp = c.createLinearGradient(0, 0, width, 0)
            ramp.addColorStop(0, "#005824fa")
            ramp.addColorStop(.15, bright ? "#9660ff" : "#6a3de5")
            if (hollow) {
                const gap = Math.min(.16, 34/width)
                ramp.addColorStop(.37-gap, bright ? "#ff54ce" : "#d52baa")
                ramp.addColorStop(.5-gap, "#00ff54ce")
                ramp.addColorStop(.5+gap, "#008d50ff")
                ramp.addColorStop(.63+gap, "#8d50ff")
            } else {
                ramp.addColorStop(.38, bright ? "#ff54ce" : "#d52baa")
                ramp.addColorStop(.59, "#8d50ff")
            }
            ramp.addColorStop(.83, bright ? "#37edff" : "#008aee")
            ramp.addColorStop(1, "#001accff")
            c.strokeStyle = ramp
            const strands = width < 200 ? 7 : listening ? 14 : 20
            const steps = listening ? 96 : 160
            // Тонкі лінії переплітаються, розходяться на гребенях і сходяться на краях.
            for (let i = 0; i < strands; i++) {
                const t = i / (strands - 1)
                c.beginPath()
                for (let j = 0; j <= steps; ++j) {
                    const u = j / steps
                    const gate = hollow ? Math.pow(Math.abs(2*u - 1), 1.5) : 1
                    const energy = listening ? .23 + .50*amp + .27*bass : 1
                    const a = Math.sin(Math.PI*u) * gate * (hollow ? 1.18 : listening ? .43 : .36) * energy
                    const ph = listening ? phase : 0
                    const y = .5 + a * (.68 * Math.sin((14+4*mid)*u + 2.9*t + ph) + .32 * Math.sin((25+10*high)*u - 3*t - ph*1.65) + .32 * (t - .5))
                    if (!j) c.moveTo(0, y*height)
                    else c.lineTo(u*width, y*height)
                }
                const outer = i === 0 || i === strands - 1
                if (outer) {
                    c.lineWidth = 8
                    c.globalAlpha = .065
                    c.stroke()
                }
                c.lineWidth = outer ? 1.4 : .85
                c.globalAlpha = outer ? .94 : .26 + .14*Math.sin(7*t) + (listening ? .12*amp : 0)
                c.stroke()
            }
        }
    }
}
