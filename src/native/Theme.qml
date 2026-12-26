pragma Singleton
import QtQuick

// Бруталізм: папір і чорнило, тонкі чорні рамки, прямі кути, лаймовий акцент. Кольори приходять із bridge.theme()
QtObject {
    property var c: backend.theme
    readonly property bool dark: c.mode === "dark"
    readonly property color bg: c.bg
    readonly property color side: "#0a0a0a"          // меню чорне в обох темах
    readonly property color card: c.card
    readonly property color box: c.box               // блок усередині картки
    readonly property color fill: c.fill
    readonly property color field: c.field
    readonly property color line: c.line             // тонкі поділки
    readonly property color line2: c.line2           // рамки вікон, що спливають
    readonly property color edge: c.edge             // рамки карток, кнопок, полів
    readonly property color text: c.text
    readonly property color text2: c.text2
    readonly property color muted: c.muted
    readonly property color faint: c.faint
    readonly property color accent: c.accent
    readonly property color link: c.link             // «кольорове чорнило»: лайм на папері не читається
    readonly property color on: .299 * accent.r + .587 * accent.g + .114 * accent.b > .5 ? "#0a0a0a" : "#ffffff"
    readonly property color sel: c.sel
    readonly property color ico: c.ico
    readonly property color violet: "#5b3df5"
    readonly property color pick: dark ? accent : "#0a0a0a"      // обраний сегмент
    readonly property color pickInk: dark ? on : "#f5f4ef"
    readonly property color meter: dark ? accent : "#0a0a0a"     // смужки виконання
    readonly property color good: "#8fd400"
    readonly property color warn: "#ff9d1e"
    readonly property color bad: "#ff4a3d"
    readonly property color goodInk: dark ? accent : "#3f6f00"
    readonly property color warnInk: dark ? warn : "#a35400"
    readonly property color badInk: dark ? bad : "#cf1f12"
    readonly property color tg: dark ? "#9d89ff" : violet
    readonly property color plum: "#f3f2ed"
    readonly property color paper: "#f3f2ed"         // написи на чорному меню
    readonly property color paper2: "#c9c8c2"
    readonly property color ash: "#8f8e88"
    readonly property color coal: "#1c1c1c"
    readonly property color hair: "#3a3a3a"
    readonly property string font: "Manrope"
    readonly property string head: "Brut Head"
    readonly property string label: "Brut Label"
    readonly property bool motion: c.motion
    function a(col, k) { const q = Qt.color(col); return Qt.rgba(q.r, q.g, q.b, k) }
    function mix(x, y, k) { const p = Qt.color(x), q = Qt.color(y); return Qt.rgba(p.r + (q.r - p.r) * k, p.g + (q.g - p.g) * k, p.b + (q.b - p.b) * k, 1) }
}
