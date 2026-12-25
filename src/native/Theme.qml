pragma Singleton
import QtQuick

// Кольори приходять із налаштувань програми (ті самі, що в стилі «Космос»)
QtObject {
    property var c: backend.theme
    readonly property bool dark: c.mode === "dark"
    readonly property color bg: c.bg
    readonly property color side: c.side
    readonly property color card: c.card
    readonly property color fill: c.fill
    readonly property color field: c.field
    readonly property color line: c.line
    readonly property color line2: c.line2
    readonly property color text: c.text
    readonly property color text2: c.text2
    readonly property color muted: c.muted
    readonly property color faint: c.faint
    readonly property color accent: c.accent
    readonly property color link: c.link
    readonly property color on: .299 * accent.r + .587 * accent.g + .114 * accent.b > .58 ? "#0d1526" : "#ffffff"      // напис на акценті: на світлому кольорі — темний
    readonly property color sel: c.sel
    readonly property color ico: c.ico
    readonly property color good: "#8fe06a"
    readonly property color warn: "#ffb03a"
    readonly property color bad: "#ff6464"
    readonly property color goodInk: dark ? good : "#3c8a1e"      // для тексту: на світлому тлі яскраві кольори не читаються
    readonly property color warnInk: dark ? warn : "#a86200"
    readonly property color badInk: dark ? bad : "#c9353b"
    readonly property color tg: "#2aabee"
    readonly property color plum: "#4d4866"
    readonly property string font: "Manrope"
    readonly property bool motion: c.motion
    function a(col, k) { const q = Qt.color(col); return Qt.rgba(q.r, q.g, q.b, k) }
    function mix(x, y, k) { const p = Qt.color(x), q = Qt.color(y); return Qt.rgba(p.r + (q.r - p.r) * k, p.g + (q.g - p.g) * k, p.b + (q.b - p.b) * k, 1) }
}
