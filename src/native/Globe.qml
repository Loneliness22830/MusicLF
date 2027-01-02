import QtQuick
import QtQuick.Shapes

// Планета каналу: навколо — звукова корона наступної пісні, від домашньої точки (Україна) розходяться промені. Крутиться мишкою,
// подвійний клік переставляє домашню точку.
// Коліщатко наближає: з'являються кордони, області й міста (карту регіону завантажує лише тоді). На слабкій відеокарті сама зменшує деталізацію.
Item {
    id: g
    objectName: "standbyGlobe"
    property real cx: width / 2
    property real cy: height / 2
    property real base: 300                  // радіус без наближення
    property real lz: 0                      // наближення (логарифм): так воно рівномірне на око
    readonly property real zoom: Math.exp(lz)
    readonly property real near: Math.max(0, Math.min(1, (zoom - 1.12) / .8))     // 0 — звичайна планета, 1 — роздивляємось
    readonly property real maxZoom: 45000 / base
    readonly property real radius: base * zoom
    property bool flatMap: App.pref("globe_flat", false)
    readonly property bool flat: flatMap && lz < .02      // наближаємо завжди кулю: на ній форми країн не розтягнуті
    property bool day: App.pref("globe_day", false)
    readonly property bool still: !Theme.motionEnabled
    readonly property bool decorMotion: Theme.motion && !still && !Theme.eco && qualityStep < 3
    // At deep zoom synthetic spark animation is zero in the shader.
    readonly property bool planetMotion: decorMotion && zoom < 2.6
    property real lon: 21
    property real lat: 28
    property var pin: App.pref("globe_home", [30.5, 50.4])
    property string wave                     // хвиля наступної пісні (картинка 180×1)
    // At deep zoom/flat map the music crown is not drawn. Release the
    // decoder tap entirely, not just the crown animation.
    readonly property bool wantsMusic: g.visible && !g.still && !g.flat && !Theme.lite && g.zoom < 1.8
    Binding { target:App; property:"standbyWaveShown"; value:g.wantsMusic }
    readonly property bool musicPlaying: g.wantsMusic && !!App.deck && App.deck.waveRunning
    property real musicMix: 0
    property var musicBands: Array(24).fill(0)
    function resetMusic() { musicMix=0; musicBands=Array(24).fill(0) }
    onMusicPlayingChanged: if (!App.visualActive || g.still || g.flat || Theme.lite || g.zoom >= 1.8) resetMusic()
    readonly property bool visualRunning: animationClock.running
    Connections {
        target: App
        function onVisualActiveChanged() {
            if (!App.visualActive) {
                g.vx = 0; g.hold = null; g.resetMusic();g.interacting=false;settleQuality.stop()
                if (zoomer.running) zoomer.complete()
                if (fly.running) fly.complete()
                if (swap.running) swap.complete()
            }
        }
    }
    property real part: 0                    // скільки лишилось до поста: 1 — увесь проміжок, 0 — час настав
    property bool alive: false               // чи є наступний пост
    property real burst: -99                 // коли (за t) вийшов останній пост — спалах
    function fire() { if (decorMotion) burst = t }
    property real vx: 0
    // Bound both the shader work and the physical offscreen buffer, even on
    // HiDPI/fullscreen and while zoomed in. Interaction temporarily uses a
    // lower tier; after a pause it settles into the user's selected profile.
    property int qualityStep: 0
    readonly property real quality: [1.,.82,.66,.50][qualityStep]
    readonly property bool changingCamera: drag.pressed || zoomer.running || fly.running || Math.abs(vx) > .002/zoom
    property bool interacting: false
    onChangingCameraChanged: {
        if (changingCamera) { settleQuality.stop(); interacting=true }
        else settleQuality.restart()
    }
    Timer { id: settleQuality; interval: 220; onTriggered: g.interacting=false }
    readonly property real profileScale: Theme.highDetail ? 1. : Theme.eco ? .50 : .72
    onProfileScaleChanged: {qualityStep=0;slowSamples=0;fastSamples=0;qualityChangedAt=Date.now()}
    readonly property real pixelBudget: Theme.highDetail ? 1800000 : Theme.eco ? 400000 : 850000
    readonly property real renderScale: Math.min(profileScale*quality*(interacting ? .76 : 1.), Math.sqrt(pixelBudget/Math.max(1.,width*height*Screen.devicePixelRatio*Screen.devicePixelRatio)))
    readonly property real shaderQuality: Theme.highDetail && qualityStep===0 && !interacting ? 1. : Theme.eco || qualityStep>=2 || interacting ? .48 : .72
    readonly property int renderWidth: Math.max(1,Math.round(width*Screen.devicePixelRatio*renderScale/16)*16)
    readonly property int renderHeight: Math.max(1,Math.round(height*Screen.devicePixelRatio*renderScale/16)*16)
    property int slowSamples: 0
    property int fastSamples: 0
    property real qualityChangedAt: 0
    function observeLatency(elapsed,budget,now) {
        if (backend.keepQuality || elapsed <= 0 || budget <= 0) return
        const ratio=elapsed/budget
        if (ratio>1.55) { slowSamples+=ratio>3.5?3:1;fastSamples=0 }
        else {slowSamples=Math.max(0,slowSamples-1);fastSamples=ratio<1.25?fastSamples+1:0}
        // Upgrade much more slowly than downgrade, to avoid repeated GPU
        // allocations and stuttering when load fluctuates near a threshold.
        if (slowSamples>=4 && qualityStep<3 && now-qualityChangedAt>900) {
            qualityStep++;qualityChangedAt=now;slowSamples=0;fastSamples=0
        } else if (fastSamples>=100 && qualityStep>0 && !interacting && now-qualityChangedAt>8000) {
            qualityStep--;qualityChangedAt=now;slowSamples=0;fastSamples=0
        }
    }
    // A severely overloaded idle globe can stop decorative motion completely.
    // Probe for recovery infrequently, otherwise the quality would stay low
    // forever after only a temporary slowdown.
    Timer {
        interval:12000; repeat:true
        running:App.visualActive && g.qualityStep>0 && !animationClock.running && !backend.keepQuality
        onTriggered:if(Date.now()-g.qualityChangedAt>10000&&!g.interacting){
            g.qualityStep--;g.qualityChangedAt=Date.now();g.fastSamples=0;g.slowSamples=0
        }
    }
    property real t: 0
    property real planetTime: 0
    readonly property int bodyInterval: Theme.highDetail ? 70 : 180

    property real pinX: 0
    property real pinY: 0
    property bool pinSeen: false
    readonly property real rad: Math.PI / 180
    onFlatMapChanged: { App.setPref("globe_flat", flatMap); if (flatMap) reset() }
    onFlatChanged: swap.restart()
    onDayChanged: { App.setPref("globe_day", day); swap.restart() }
    onLonChanged: place(); onLatChanged: place(); onRadiusChanged: { steady(); place() } onCxChanged: place(); onCyChanged: place(); onPinChanged: place()
    // наближення тримає під мишкою ту саму точку землі
    property var hold: null
    function steady() { if (hold && zoom > 1.02) for (let i = 0; i < 3; i++) { const q = geo(hold.x, hold.y); if (!q) break; lon += norm(hold.p[0] - q[0]); lat = Math.max(-80, Math.min(80, lat + hold.p[1] - q[1])) } }
    function zoomAt(k, x, y) {
        fly.stop(); vx = 0; const from = zoomer.running ? zoomer.to : lz, at = geo(x, y)
        const top = at && at[0] > 13 && at[0] < 49 && at[1] > 41 && at[1] < 57 ? maxZoom : Math.max(zoom, 3200 / base)      // докладна карта є лише для нашого регіону, далі було б розмито
        const to = Math.max(0, Math.min(Math.log(top), from + k)), p = to > from ? at : null; hold = p ? {x: x, y: y, p: p} : null
        zoomer.to = to; zoomer.restart()
    }
    function look(o, a, z) { zoomer.stop(); hold = null; vx = 0; fly.o = lon + norm(o - lon); fly.a = a; fly.z = Math.log(z); fly.restart() }
    function ukraine() { look(31.3, 48.55, Math.min(maxZoom, Math.min(width * .82 / 13.2, (height - 150) / 9.0) * 57.3 / base)) }
    function reset() { look(pin[0] - 9, Math.max(-30, Math.min(34, pin[1] * .56)), 1) }
    NumberAnimation { id: zoomer; target: g; property: "lz"; duration: Theme.motion ? 260 : 0; easing.type: Easing.OutCubic }
    ParallelAnimation { id: fly; property real o; property real a; property real z; readonly property int ms: Theme.motion ? 1300 : 0
        NumberAnimation { target: g; property: "lon"; to: fly.o; duration: fly.ms * .8; easing.type: Easing.InOutCubic }
        NumberAnimation { target: g; property: "lat"; to: fly.a; duration: fly.ms * .8; easing.type: Easing.InOutCubic }
        NumberAnimation { target: g; property: "lz"; to: fly.z; duration: fly.ms; easing.type: Easing.InOutCubic } }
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

    Image { id: map; source: "earth.png"; sourceSize: Theme.eco ? Qt.size(1024,512) : Qt.size(2048,1024); asynchronous: true; mipmap: true; visible: false; cache: false }
    // Detailed textures load once per visit with zoom hysteresis. Crossing a
    // threshold repeatedly while scrolling no longer repeatedly decodes PNGs.
    readonly property bool detail: zoom > 1.25
    property bool regionLoaded: false
    readonly property bool regionRequested: zoom > 1.35 && App.foreground
    onRegionRequestedChanged: {
        if(regionRequested){unloadRegion.stop();regionLoaded=true}
        else unloadRegion.restart()
    }
    Timer { id: unloadRegion; interval: 1800; onTriggered: if (!g.regionRequested) g.regionLoaded=false }
    Image { id: reg; source: g.regionLoaded && App.foreground ? "region.png" : ""; asynchronous: true; mipmap: true; visible: false; cache: false }
    Image { id: lin; source: g.regionLoaded && App.foreground ? "borders.png" : ""; asynchronous: true; mipmap: true; visible: false; cache: false }
    ShaderEffect {
        id: fx
        objectName: "planetShader"
        anchors.fill: parent; visible: GraphicsInfo.api !== GraphicsInfo.Software && status !== ShaderEffect.Error
        property variant tMap: map
        property variant tReg: reg
        property variant tLin: lin
        property real uZoom: g.zoom
        property real det: reg.status === Image.Ready && lin.status === Image.Ready ? 1 : 0
        Behavior on det { NumberAnimation { duration: Theme.motion ? 450 : 0 } }
        property real uDet: g.detail ? det * Math.max(0, Math.min(1, (g.zoom - 1.3) / 1.1)) : 0
        property color uLine: Theme.nightAccent
        property real uR: g.radius
        property real uT: g.planetTime
        property real uQuality: g.shaderQuality
        property real uDay: g.day ? 1 : 0
        property real uFlat: g.flat ? 1 : 0
        property real uReady: 0
        property real uMode: Theme.look === "neon" ? 2 : Theme.globe
        property real uGrade: Theme.globeK
        property color uBg: Theme.night
        property color uGa: Theme.globeA
        property color uGm: Theme.globeMid
        property color uGb: Theme.globeB
        property vector2d uRes: Qt.vector2d(width, height)
        property vector2d uC: Qt.vector2d(g.cx, height - g.cy)
        property vector2d uRot: Qt.vector2d(g.lon * g.rad, g.lat * g.rad)
        fragmentShader: "globe.frag.qsb"
        // Always cache the planet, even at high detail. The music crown and
        // time/other controls can repaint independently without rerendering
        // the expensive surface. No supersized offscreen allocations.
        layer.enabled: visible; layer.smooth: true
        layer.textureSize: Qt.size(g.renderWidth,g.renderHeight)
        NumberAnimation on uReady { running: map.status === Image.Ready; from: 0; to: 1; duration: Theme.motion ? 900 : 1; easing.type: Easing.InOutQuad }
    }
    // відеокарта не прийняла шейдер — проста куля, щоб екран не був порожнім
    Shape {
        objectName: "planetFallback"
        anchors.fill: parent; visible: GraphicsInfo.api === GraphicsInfo.Software || fx.status === ShaderEffect.Error; preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeWidth: -1
            fillGradient: RadialGradient { centerX: g.cx - g.radius * .32; centerY: g.cy - g.radius * .37; focalX: centerX; focalY: centerY; centerRadius: g.radius * 1.43
                GradientStop { position: 0; color: Theme.globeB }
                GradientStop { position: .28; color: Theme.globeMid }
                GradientStop { position: .78; color: Theme.globeA }
                GradientStop { position: 1; color: Theme.mix(Theme.globeA, Theme.night, .42) } }
            PathAngleArc { centerX: g.cx; centerY: g.cy; radiusX: g.radius; radiusY: g.radius; startAngle: 0; sweepAngle: 360 } }
    }
    SequentialAnimation { id: swap; ScriptAction { script: fx.opacity = 0 } NumberAnimation { target: fx; property: "opacity"; to: 1; duration: Theme.motion ? 320 : 0 } }

    Timer {
        id: animationClock
        // Crown/rotation frames are independent of the expensive planet
        // twinkle/idle drift. While zoomed, monitor latency and use the same
        // adaptive quality as the regular view.
        property real last: 0
        property real idle: 0
        property real lastBody: 0
        interval: g.changingCamera || g.musicPlaying || g.musicMix>.002 ? (Theme.highDetail ? 33 : Theme.eco ? 66 : 42) + g.qualityStep*9 : g.zoom > 2 ? 180 : Theme.highDetail ? 70 : 100
        repeat: true
        running: App.visualActive && g.visible && (g.planetMotion || g.musicPlaying || g.musicMix > .002 || g.changingCamera || g.vx !== 0) && map.status === Image.Ready
        onRunningChanged: { last=0;lastBody=0;g.slowSamples=0;g.fastSamples=0 }
        onTriggered: {
            const now=Date.now(), elapsed=last?now-last:interval, dt=Math.min(100,elapsed)
            if(last && (g.changingCamera || g.musicPlaying || g.decorMotion)) g.observeLatency(elapsed,interval,now)
            last=now
            if (g.decorMotion) g.t += dt / 1000
            const bodyTick=g.planetMotion && (!lastBody || now-lastBody>=g.bodyInterval+g.qualityStep*40)
            const bodyDt=lastBody?Math.min(350,now-lastBody):g.bodyInterval
            if(bodyTick){lastBody=now;g.planetTime=g.t}
            if (g.musicPlaying || g.musicMix > .002) {
                const raw = g.musicPlaying ? backend.waveSpectrum() : null
                const out = []
                const blend = 1 - Math.exp(-dt / (g.musicPlaying ? 130 : 240))
                g.musicMix += ((g.musicPlaying ? 1 : 0) - g.musicMix) * blend
                for (let i = 0; i < 24; i++) {
                    const a = g.musicBands[i], b = Number(raw ? raw[i] || 0 : 0)
                    out.push(a + (b - a) * (1 - Math.exp(-dt / (b > a ? 65 : 230))))
                }
                g.musicBands = out
                if (!g.musicPlaying && g.musicMix < .003) g.resetMusic()
            }
            if (drag.pressed) { idle = now; return }
            if (Math.abs(g.vx) > .002 / g.zoom) { g.lon += g.vx * dt; g.vx *= Math.pow(.994, dt); idle = now }
            else { g.vx = 0
                if (bodyTick && now - idle > 9000 && g.lz < .1 && !fly.running && !g.interacting) { g.lon += g.norm(g.pin[0] - 9 + 9 * Math.sin(now / 21000) - g.lon) * Math.min(1, bodyDt / 2600); g.lat += (Math.max(-30, Math.min(34, g.pin[1] * .56)) - g.lat) * Math.min(1, bodyDt / 2600) } }
        }
    }

    Item { anchors.fill: parent; opacity: 1 - g.near; visible: opacity > .01
        Crown { g: g }
        Loader { anchors.fill: parent; active: !Theme.eco && !Theme.lite && GraphicsInfo.api !== GraphicsInfo.Software; visible: g.near < .95; sourceComponent: Beams { g: g; opacity: fx.uReady } } }

    // домашня точка: звідси канал розсилає музику
    Item {
        x: g.pinX; y: g.pinY; opacity: g.pinSeen && fx.uReady > .5 && g.zoom < 2 ? 1 : 0
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 250 } }
        readonly property real s: g.base * .15
        readonly property real k: g.t % 3.2 / 3.2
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
        onPressed: e => { fly.stop(); zoomer.stop(); g.hold = null; x0 = e.x; y0 = e.y; lon0 = g.lon; lat0 = g.lat; at = Date.now(); g.vx = 0 }
        onPositionChanged: e => { const k = g.flat ? 180 / (1.3 * g.radius) : 57.3 / g.radius / (1 + g.near * (1 / Math.cos(g.lat * g.rad) - 1)), now = Date.now(), nl = lon0 - (e.x - x0) * k
            g.vx = (nl - g.lon) / Math.max(8, now - at) * .6 + g.vx * .4; at = now; g.lon = nl; if (!g.flat) g.lat = Math.max(-75, Math.min(75, lat0 + (e.y - y0) * 57.3 / g.radius)) }
        onWheel: w => g.zoomAt(w.angleDelta.y / 120 * .34, w.x, w.y)
        onReleased: { if (Date.now() - at > 80) g.vx = 0; { const m = .12 / g.zoom; g.vx = Math.max(-m, Math.min(m, g.vx)) } }
        onDoubleClicked: e => { if (g.zoom > 1.3) return g.zoomAt(.9, e.x, e.y); const p = g.geo(e.x, e.y); if (p) { g.pin = [+p[0].toFixed(2), +p[1].toFixed(2)]; App.setPref("globe_home", g.pin) } }
    }

    // Keep the small city pool across brief threshold crossings; it is
    // released after the zoom settles out, not during wheel gestures.
    property bool citiesLoaded: false
    readonly property bool citiesRequested: zoom>1.7
    onCitiesRequestedChanged: {
        if(citiesRequested){unloadCities.stop();citiesLoaded=true}
        else unloadCities.restart()
    }
    Timer{id:unloadCities;interval:1400;onTriggered:if(!g.citiesRequested)g.citiesLoaded=false}
    Loader { anchors.fill: parent; active: g.citiesLoaded; asynchronous: true; visible:g.citiesRequested; sourceComponent: Cities { globe: g } }
}
