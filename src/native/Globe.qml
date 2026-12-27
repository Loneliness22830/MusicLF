import QtQuick
import QtQuick.Shapes

// Планета каналу: навколо — звукова корона наступної пісні, від домашньої точки (Україна) розходяться промені. Крутиться мишкою,
// подвійний клік переставляє домашню точку. На слабкій відеокарті сама зменшує деталізацію.
Item {
    id: g
    property real cx: width / 2
    property real cy: height / 2
    property real radius: 300
    property bool flat: App.pref("globe_flat", false)
    property bool day: App.pref("globe_day", false)
    property bool still: !Theme.motion
    property real lon: 21
    property real lat: 28
    property var pin: App.pref("globe_home", [30.5, 50.4])
    property string wave                     // хвиля наступної пісні (картинка 180×1)
    property real part: 0                    // скільки лишилось до поста: 1 — увесь проміжок, 0 — час настав
    property bool alive: false               // чи є наступний пост
    property real burst: -99                 // коли (за t) вийшов останній пост — спалах
    function fire() { if (!still) burst = t }
    property real vx: 0
    property real quality: 1
    property real t: 0
    property real pinX: 0
    property real pinY: 0
    property bool pinSeen: false
    readonly property real rad: Math.PI / 180
    onFlatChanged: { App.setPref("globe_flat", flat); swap.restart() }
    onDayChanged: { App.setPref("globe_day", day); swap.restart() }
    onLonChanged: place(); onLatChanged: place(); onRadiusChanged: place(); onCxChanged: place(); onCyChanged: place(); onPinChanged: place()
    function norm(d) { return ((d + 540) % 360 + 360) % 360 - 180 }
    function place() {
        if (flat) { const d = norm(pin[0] - lon); pinX = cx + d / 180 * 1.3 * radius; pinY = cy - pin[1] / 90 * .65 * radius; pinSeen = Math.abs(d) < 165; return }
        const L = (pin[0] - lon) * rad, a = pin[1] * rad, b = lat * rad, y0 = Math.sin(a), z0 = Math.cos(a) * Math.cos(L)
        pinX = cx + Math.cos(a) * Math.sin(L) * radius * 1.012; pinY = cy - (y0 * Math.cos(b) - z0 * Math.sin(b)) * radius * 1.012; pinSeen = y0 * Math.sin(b) + z0 * Math.cos(b) > .12
    }
    function geo(X, Y) {
        const x = (X - cx) / radius, y = -(Y - cy) / radius
        if (flat) { const qx = x / 1.3, qy = y / .65; return Math.abs(qx) < 1 && Math.abs(qy) < 1 ? [norm(lon + qx * 180), qy * 90] : null }
        const r2 = x * x + y * y; if (r2 >= 1) return null
        const z = Math.sqrt(1 - r2), b = lat * rad, y1 = y * Math.cos(b) + z * Math.sin(b), z1 = -y * Math.sin(b) + z * Math.cos(b)
        return [norm(lon + Math.atan2(x, z1) / rad), Math.asin(Math.max(-1, Math.min(1, y1))) / rad]
    }

    Image { id: map; source: "earth.png"; asynchronous: true; mipmap: true; visible: false; cache: false }
    ShaderEffect {
        id: fx
        anchors.fill: parent
        property variant tMap: map
        property real uR: g.radius
        property real uT: g.still ? 0 : g.t
        property real uDay: g.day ? 1 : 0
        property real uFlat: g.flat ? 1 : 0
        property real uReady: 0
        property real uMode: Theme.look === "neon" ? 2 : Theme.globe
        property real uGrade: Theme.globeK
        property color uBg: Theme.night
        property color uGa: Theme.globeA
        property color uGb: Theme.globeB
        property vector2d uRes: Qt.vector2d(width, height)
        property vector2d uC: Qt.vector2d(g.cx, height - g.cy)
        property vector2d uRot: Qt.vector2d(g.lon * g.rad, g.lat * g.rad)
        fragmentShader: "globe.frag.qsb"
        layer.enabled: g.quality < 1; layer.smooth: true
        layer.textureSize: Qt.size(Math.round(width * Screen.devicePixelRatio * g.quality), Math.round(height * Screen.devicePixelRatio * g.quality))
        NumberAnimation on uReady { running: map.status === Image.Ready; from: 0; to: 1; duration: Theme.motion ? 900 : 1; easing.type: Easing.InOutQuad }
    }
    // відеокарта не прийняла шейдер — проста куля, щоб екран не був порожнім
    Shape {
        anchors.fill: parent; visible: fx.status === ShaderEffect.Error; preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeWidth: -1
            fillGradient: RadialGradient { centerX: g.cx + g.radius * .3; centerY: g.cy - g.radius * .25; focalX: centerX; focalY: centerY; centerRadius: g.radius * 1.3
                GradientStop { position: 0; color: Theme.night } GradientStop { position: .62; color: Theme.coal } GradientStop { position: 1; color: Theme.ash } }
            PathAngleArc { centerX: g.cx; centerY: g.cy; radiusX: g.radius; radiusY: g.radius; startAngle: 0; sweepAngle: 360 } }
    }
    SequentialAnimation { id: swap; ScriptAction { script: fx.opacity = 0 } NumberAnimation { target: fx; property: "opacity"; to: 1; duration: 320 } }

    Timer {
        // 30 кадрів на секунду вистачає; коли вікно сховане чи згорнуте — не малюємо взагалі
        property real last: 0
        property real idle: 0
        property real sum: 0
        property int n: 0
        property int lag: -1
        interval: 33; repeat: true
        running: backend.shown && root.visibility !== Window.Minimized && (!g.still || g.vx !== 0) && map.status === Image.Ready
        onRunningChanged: { last = 0; sum = 0; n = 0 }
        onTriggered: {
            const now = Date.now(), dt = last ? Math.min(100, now - last) : 33
            if (last) { sum += now - last; if (++n === 30) { const av = sum / 30; n = 0; sum = 0; lag = av > 62 ? lag + 1 : Math.min(lag, 0)
                if (lag >= 2 && !backend.keepQuality) { lag = 0; if (g.quality > .5) g.quality = Math.max(.5, g.quality * .78); else g.still = true } } }
            last = now; g.t += dt / 1000
            if (drag.pressed) { idle = now; return }
            if (Math.abs(g.vx) > .002) { g.lon += g.vx * dt; g.vx *= Math.pow(.994, dt); idle = now }
            else { g.vx = 0
                if (now - idle > 9000) { g.lon += g.norm(g.pin[0] - 9 + 9 * Math.sin(now / 21000) - g.lon) * Math.min(1, dt / 2600); g.lat += (Math.max(-30, Math.min(34, g.pin[1] * .56)) - g.lat) * Math.min(1, dt / 2600) } }
        }
    }

    Crown { g: g }
    Beams { anchors.fill: parent; g: g; opacity: fx.uReady }

    // домашня точка: звідси канал розсилає музику
    Item {
        x: g.pinX; y: g.pinY; opacity: g.pinSeen && fx.uReady > .5 ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 250 } }
        readonly property real s: g.radius * .15
        readonly property real k: g.still ? 0 : g.t % 3.2 / 3.2
        Rectangle { anchors.centerIn: parent; width: parent.s * (1 + 1.1 * parent.k); height: width; radius: width / 2; color: "transparent"; border.color: Theme.a(Theme.mix(Theme.nightAccent, "#ffffff", .4), .8 * (1 - parent.k)); border.width: 1.5 }
        Rectangle { anchors.centerIn: parent; width: parent.s; height: width; radius: width / 2; color: Theme.a(Theme.nightAccent, .26) }
        Rectangle { anchors.centerIn: parent; width: parent.s * .62; height: width; radius: width / 2; color: Theme.nightAccent
            Row { visible: !App.info.logo; anchors.centerIn: parent; spacing: parent.width * .075; Repeater { model: [.2, .42, .3, .15]; Rectangle { required property real modelData; width: parent.parent.width * .08; height: parent.parent.width * modelData; radius: width / 2; color: Theme.ink(Theme.nightAccent); anchors.verticalCenter: parent.verticalCenter } } }
            RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: width / 2; source: App.info.logo } }
    }

    MouseArea {
        id: drag
        anchors.fill: parent; cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        property real x0; property real y0; property real lon0; property real lat0; property real at
        onPressed: e => { x0 = e.x; y0 = e.y; lon0 = g.lon; lat0 = g.lat; at = Date.now(); g.vx = 0 }
        onPositionChanged: e => { const k = g.flat ? 180 / (1.3 * g.radius) : 57.3 / g.radius, now = Date.now(), nl = lon0 - (e.x - x0) * k
            g.vx = (nl - g.lon) / Math.max(8, now - at) * .6 + g.vx * .4; at = now; g.lon = nl; if (!g.flat) g.lat = Math.max(-75, Math.min(75, lat0 + (e.y - y0) * k)) }
        onReleased: { if (Date.now() - at > 80) g.vx = 0; g.vx = Math.max(-.12, Math.min(.12, g.vx)) }
        onDoubleClicked: e => { const p = g.geo(e.x, e.y); if (p) { g.pin = [+p[0].toFixed(2), +p[1].toFixed(2)]; App.setPref("globe_home", g.pin) } }
    }
}
