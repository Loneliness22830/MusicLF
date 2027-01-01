import QtQuick

// Лише заставка в інтерфейсі, коли у пісні немає зображення.
// Одна назва дає однакову палітру в черзі, плеєрі й на сторінці «Сьогодні».
Canvas {
    id: art
    required property string title
    required property real corner
    onTitleChanged: requestPaint()
    onCornerChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        if (width < 1 || height < 1) return
        const c = getContext("2d")
        c.reset()
        let seed = 0
        for (let i = 0; i < title.length; ++i)
            seed = (seed * 31 + title.charCodeAt(i)) & 65535
        const colors = [
            ["#281057", "#fa25a6", "#ffbb6a", "#7346ff", "#41edff"],
            ["#071d49", "#058fd1", "#80fff4", "#1b54fd", "#fe63fd"],
            ["#301757", "#e5465d", "#ffd080", "#ce2da3", "#ffae55"],
            ["#20124a", "#733df5", "#ffc5ff", "#583bee", "#ff57cf"],
            ["#071642", "#00b494", "#caff93", "#1b76dd", "#25ffd9"],
            ["#280832", "#da2056", "#ffa195", "#7116be", "#ff6897"],
            ["#1c0a64", "#f425bd", "#ffca8d", "#8444ff", "#26f4ff"]
        ][seed % 7]
        const big = width >= 100
        const w = width, h = height
        c.beginPath()
        c.roundedRect(0, 0, w, h, corner, corner)
        c.clip()
        function glow(x, y, r, color, opacity) {
            const g = c.createRadialGradient(x, y, 0, x, y, r)
            g.addColorStop(0, color)
            g.addColorStop(1, Qt.alpha(color, 0))
            c.fillStyle = g
            c.globalAlpha = opacity
            c.fillRect(0, 0, w, h)
            c.globalAlpha = 1
        }
        const x = (.42 + (seed % 13) / 75)*w, y = .43*h
        const r = Math.min(w, h) * .275
        c.fillStyle = "#090820"
        c.fillRect(0,0,w,h)
        glow(x, y, .88*w, colors[0], 1)
        glow(x, y, .62*w, colors[1], .75)
        glow(x, y, .41*w, colors[1], .66)
        if (big) {
            c.fillStyle = "#ffffff"
            for (let k = 1; k <= 90; ++k) {
                const a = (k*97 + k*k*11) % 251 / 251, b = (k*71 + k*k*3) % 181 / 301
                c.globalAlpha = .22 + .65*(k%9)/9
                c.beginPath()
                c.arc(a*w, b*h, k%11 ? .6 : 1.1, 0, 2*Math.PI)
                c.fill()
            }
            c.globalAlpha = 1
        }
        c.save()
        c.beginPath()
        c.arc(x, y, r, 0, 2*Math.PI)
        c.clip()
        const sun = c.createLinearGradient(0, y-r, 0, y+r)
        sun.addColorStop(0, colors[2])
        sun.addColorStop(.86, colors[1])
        c.fillStyle = sun
        if (seed % 3 === 0) {
            c.fillRect(0, 0, w, h)
            c.fillStyle = colors[0]
            c.beginPath()
            c.arc(x - r*.34, y - r*.29, r*.9, 0, Math.PI*2)
            c.fill()
        } else {
            c.fillRect(0, y-r, w, r*.87)
            for (let i=0; i<8; ++i) c.fillRect(0, y + r*(i*.14 - .11), w, r*(.123 - i*.013))
        }
        c.restore()

        // Кілька планів гір, складених із кольорових звукових хвиль.
        const line = c.createLinearGradient(0, 0, w, 0)
        line.addColorStop(0, colors[4])
        line.addColorStop(.53, colors[3])
        line.addColorStop(1, colors[1])
        const rows = big ? 26 : 6
        for (let k = 0; k < rows; ++k) {
            const t = k/rows
            const path = function(u) {
                return h*(.58 + t*.49 + .095*Math.cos(9*u - 1.9*t + seed%8)
                       + .05*Math.sin(16*u + 8*t) + .038*Math.cos(26*u - 5*t))
            }
            c.beginPath()
            c.moveTo(0, path(0))
            const n = big ? 112 : 24
            for (let i=1; i<=n; i++) c.lineTo(i*w/n, path(i/n))
            c.strokeStyle = line
            c.lineWidth = k === 0 && big ? 3.6 : 1.65
            c.globalAlpha = 1 - t*.7
            c.stroke()
            c.globalAlpha = 1
            c.lineTo(w,h); c.lineTo(0,h)
            c.fillStyle = "#0b0722"
            c.fill()
        }
        if (big) glow(w*.18, h*.65, .5*w, colors[3], .33)
    }
}
