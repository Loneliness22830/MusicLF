import QtQuick

// Статичні стрічки. Прозорі краї дають змогу поставити хвилю поряд із текстом.
Loader {
    id: wave
    property bool hollow: false
    property bool preview: false
    active: visible && (preview || (Theme.pulse && !Theme.lite)) && width > 1 && height > 1
    sourceComponent: Canvas {
        readonly property bool bright: wave.preview || Theme.dark
        readonly property bool hollow: wave.hollow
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
            const strands = width < 200 ? 7 : 20
            // Тонкі лінії переплітаються, розходяться на гребенях і сходяться на краях.
            for (let i = 0; i < strands; i++) {
                const t = i / (strands - 1)
                c.beginPath()
                for (let j = 0; j <= 160; ++j) {
                    const u = j / 160
                    const gate = hollow ? Math.pow(Math.abs(2*u - 1), 1.5) : 1
                    const a = Math.sin(Math.PI*u) * gate * (hollow ? 1.18 : .36)
                    const y = .5 + a * (.68 * Math.sin(14*u + 2.9*t) + .32 * Math.sin(25*u - 3*t) + .32 * (t - .5))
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
                c.globalAlpha = outer ? .94 : .26 + .14*Math.sin(7*t)
                c.stroke()
            }
        }
    }
}
