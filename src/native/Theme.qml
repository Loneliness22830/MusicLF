pragma Singleton
import QtQuick

// Увесь вигляд програми. Значення приходять зі стилю (looks.py через bridge.theme()); сторінки беруть кольори, форми й шрифти лише звідси.
QtObject {
    property var c: backend.theme
    readonly property string look: c.look
    // Галерея налаштувань успадковує палітру, але лишається без декоративних хвиль.
    readonly property bool clay: deco === "clay"
    readonly property bool clayWide: clay && App.viewportWidth >= 1280
    readonly property bool pulse: deco === "pulse" && App.page !== "settings"
    readonly property color pink: dark ? "#ff53c5" : "#c1269f"
    readonly property color violet: dark ? "#9864ff" : "#6934de"
    readonly property bool dark: c.mode === "dark"
    readonly property bool motionEnabled: c.motion
    readonly property bool motion: motionEnabled && App.visualActive
    readonly property bool lite: c.lite
    readonly property string performance: c.performance || "balanced"
    readonly property bool eco: performance === "eco"
    readonly property bool highDetail: performance === "high"
    readonly property int visualInterval: highDetail ? 16 : eco ? 50 : 33
    // ---- кольори ----
    readonly property color bg: c.bg
    readonly property color side: c.side             // меню
    readonly property color card: c.card
    readonly property color card2: c.card2           // нижній край картки, якщо стиль має перехід
    readonly property color pop: c.pop               // те, що спливає поверх: завжди непрозоре
    readonly property color box: c.box               // блок усередині картки
    readonly property color fill: c.fill
    readonly property color field: c.field
    readonly property color line: c.line             // тонкі поділки
    readonly property color line2: c.line2           // рамки вікон, що спливають
    readonly property color edge: c.edge             // рамки карток і полів
    readonly property color btn: c.btn
    readonly property color btnEdge: c.btnEdge
    readonly property color text: c.text
    readonly property color text2: c.text2
    readonly property color muted: c.muted
    readonly property color faint: c.faint
    readonly property color outInk: c.outInk         // написи просто на фоні, не в картці
    readonly property color outMuted: c.outMuted
    readonly property color accent: c.accent
    readonly property color accent2: c.accent2
    readonly property color link: c.link             // «кольорове чорнило» для написів
    readonly property color on: c.on
    readonly property color ico: c.ico
    readonly property color pick: c.pick             // обраний сегмент
    readonly property color pickInk: c.pickInk
    readonly property color meter: c.meter           // смужки виконання
    readonly property color good: c.good
    readonly property color warn: c.warn
    readonly property color bad: c.bad
    readonly property color goodInk: c.goodInk
    readonly property color warnInk: c.warnInk
    readonly property color badInk: c.badInk
    readonly property color danger: "#cf1f12"
    readonly property color tg: pulse ? accent2 : dark ? "#9d89ff" : "#5b3df5"
    readonly property real selK: c.selK
    // меню
    readonly property color railInk: c.rink
    readonly property color railInk2: c.rink2
    readonly property color railDim: c.rdim
    readonly property color railHair: c.rhair
    readonly property color railHot: c.rhot
    readonly property color railOn: c.ron
    readonly property color railOnInk: c.ronInk
    // екран очікування й підказки — темні в обох темах
    readonly property color night: c.nbg
    readonly property color nightCard: c.ncard
    readonly property color nightEdge: c.nedge
    readonly property color paper: c.nink
    readonly property color paper2: c.nink2
    readonly property color ash: c.ndim
    readonly property color coal: c.nhot
    readonly property color nightAccent: c.nacc
    readonly property color nightAccent2: c.nacc2
    readonly property color nightTone: c.ntone
    // ---- шрифти ----
    readonly property string font: c.font
    readonly property string head: c.head
    readonly property int hw: c.hw
    readonly property string label: c.label
    readonly property int lw: c.lw
    readonly property string tagFont: c.tagf
    readonly property int tagW: c.tagw
    readonly property int lcaps: c.caps ? Font.AllUppercase : Font.MixedCase
    readonly property int hcaps: c.hcaps ? Font.AllUppercase : Font.MixedCase
    readonly property real ws: c.ws
    readonly property real ls: c.ls
    // ---- форма ----
    readonly property real rk: c.rk
    readonly property bool invert: c.invert
    readonly property string nav: c.nav
    readonly property int back: c.back
    readonly property string deco: c.deco
    readonly property real navLeft: clayWide ? 222 : nav === "top" ? 0 : nav === "tiles" ? 96 : nav === "float" ? 84 : 72
    readonly property real navTop: nav === "top" ? 60 : 0
    // планета
    readonly property int globe: c.globe
    readonly property color globeA: c.ga
    readonly property color globeMid: c.gm
    readonly property color globeB: c.gb
    readonly property real globeK: c.gk

    function r(n) { return rk === 0 ? 0 : n * rk }                                         // заокруглення в мірі стилю
    function px(brut, usual) { return look === "brut" ? brut : Math.round(usual * c.hk) }  // вузький шрифт бруталізму набирається більшим
    function ink(col) { const q = Qt.color(col); return .299 * q.r + .587 * q.g + .114 * q.b > .5 ? "#0a0d14" : "#ffffff" }    // напис поверх кольору
    function a(col, k) { const q = Qt.color(col); return Qt.rgba(q.r, q.g, q.b, k) }
    function mix(x, y, k) { const p = Qt.color(x), q = Qt.color(y); return Qt.rgba(p.r + (q.r - p.r) * k, p.g + (q.g - p.g) * k, p.b + (q.b - p.b) * k, p.a + (q.a - p.a) * k) }
}
