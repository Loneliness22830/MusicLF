import QtQuick
import QtMultimedia

// Звук для відео: обираєш пісню й місце в ній, слухаєш разом із відео, накладаєш
Item {
    id: l
    objectName: "soundLab"
    property var video: null
    property var probe: null
    property var items: []
    property string dir: "sounds"
    property string find: ""
    property string mode: App.pref("snd_mode", "chorus")
    property var pick: null             // пісня, що зараз приміряється
    property real a: 0                  // свій відрізок, секунди пісні
    property real b: 0
    property bool busy: false
    property int audioSerial: 0
    property bool waitingAudio: false
    property bool waitingVideo: true
    property bool wanted: false
    signal closed()
    signal made(var r)
    readonly property real vd: vp.duration > 0 ? vp.duration / 1000 : probe ? probe.dur : 0
    readonly property real d: pick ? pick.d || (ap.duration > 0 ? ap.duration / 1000 : 0) : 0
    readonly property real off: mode === "custom" ? a : mode === "start" ? 0 : Math.max(0, Math.min(d * .33, d - vd - 1))
    readonly property real span: mode === "custom" ? b - a : vd
    readonly property bool on: ap.playing || vp.playing
    readonly property var view: { const q = find.toLowerCase(); return items.filter(x => !q || (x.t + " " + x.a).toLowerCase().includes(q)) }
    function mmss(t) { t = Math.max(0, t || 0); const m = Math.floor(t / 60), s = t - m * 60; return m + ":" + (s < 10 ? "0" : "") + (s % 1 ? s.toFixed(1) : s.toFixed(0)) }
    function parse(v) { const p = String(v).trim().replace(",", ".").split(":"); return p.length > 1 ? Number(p[0]) * 60 + Number(p[1]) : p[0] === "" ? NaN : Number(p[0]) }
    function take(x) {
        const token=++audioSerial
        pick=x; wanted=true; waitingAudio=true; sync=false
        ap.stop(); ap.source=""; vp.pause()
        App.prepareMedia(x.u,u=>{
            if (!l || token!==audioSerial || !pick || pick.u!==x.u) return
            waitingAudio=false
            if (!u) { App.toast("Пісня не відкривається", "error"); return }
            sync=true; ap.source=u
            if (x.d) { spot(); if(wanted)run() }
            else if (wanted) ap.play()
        }, "soundlab-audio")
    }
    function spot() { const n = Math.min(vd || 15, d), s = Math.max(0, Math.min(d * .33, d - n)); a = Math.round(s * 10) / 10; b = Math.round((s + n) * 10) / 10 }
    property bool sync: false           // щойно відкрили пісню — стрибнути на потрібне місце, коли завантажиться
    function run() { if (!pick) return; wanted=true; if (waitingAudio || waitingVideo || !String(ap.source)) return; App.hush(); vp.position = 0; ap.position = off * 1000; ap.play(); vp.play() }
    function halt() { wanted=false; ap.pause(); vp.pause() }
    function setCut(x, y) { const top = vd || d; x = Math.max(0, Math.min(x, d - 1)); y = Math.max(x + 1, Math.min(y, d, x + top)); a = Math.round(x * 10) / 10; b = Math.round(y * 10) / 10 }
    function put() { halt(); ++audioSerial; waitingAudio=false; sync=false; busy = true; ap.source = ""; const x = {op: "addsound", rel: video.rel, snd: pick.id, mode: mode}; if (mode === "custom") { x.start = a; x.end = b } App.call("fv", x, r => { busy = false; if (r.videos) made(r) }) }
    onModeChanged: { App.setPref("snd_mode", mode); if (pick && on) run() }
    Component.onCompleted: {
        App.hush()
        App.call("fv", {op: "sounds"}, r => { if (r.ok) { items = r.items; dir = r.sounds_dir } })
        App.prepareMedia(backend.file(App.root(video.rel)),u=>{
            if (!l) return
            waitingVideo=false; vp.source=u
            if (wanted && pick && !waitingAudio) run()
        }, "soundlab-video")
    }

    MediaPlayer { id: vp; videoOutput: vo; onMediaStatusChanged: { if (vp.mediaStatus === MediaPlayer.EndOfMedia && l.pick && l.wanted) l.run() } }
    MediaPlayer { id: ap; audioOutput: AudioOutput { device: App.audioDevice; volume: App.vol }
        onMediaStatusChanged: if (l.sync && (ap.mediaStatus === MediaPlayer.LoadedMedia || ap.mediaStatus === MediaPlayer.BufferedMedia)) { l.sync = false; if (l.b <= l.a || l.b > l.d) l.spot(); if(l.wanted)l.run() } }
    Timer { interval: 100; repeat: true; running: ap.playing; onTriggered: if (l.span > 0 && ap.position / 1000 >= l.off + l.span) ap.pause() }
    Connections { target: App; function onPlaySong() { l.halt() } function onPauseVideos() { l.halt() } }

    Txt { x: 16; y: 12; height: 32; width: parent.width - 60; text: "Звук для «" + (l.video ? l.video.name : "") + "»"; font.weight: 600; elide: Text.ElideMiddle }
    Btn { anchors { right: parent.right; rightMargin: 8 } y: 12; icon: "close"; kind: "ghost"; tip: "Закрити"; onClicked: { l.halt(); l.closed() } }
    Rectangle { id: stage; x: 16; y: 52; width: parent.width - 32; height: Math.min(230, l.height * .32); radius: Theme.r(12); color: "#000"; clip: true
        Image { visible: vp.position < 1 && !vp.playing; anchors.fill: parent; source: l.probe ? l.probe.th : ""; fillMode: Image.PreserveAspectFit }
        VideoOutput { id: vo; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectFit }
        Rectangle { visible: !!l.pick; anchors.centerIn: parent; width: 50; height: 50; radius: Theme.r(25); color: Qt.rgba(0, 0, 0, .55); opacity: l.on && !sth.hovered ? 0 : 1; Icon { anchors.centerIn: parent; name: l.on ? "pause" : "play"; size: 25; color: "#fff" } }
        HoverHandler { id: sth; cursorShape: l.pick ? Qt.PointingHandCursor : Qt.ArrowCursor } TapHandler { enabled: !!l.pick; onTapped: l.on ? l.halt() : l.run() } }

    Column {
        id: top
        x: 16; y: stage.y + stage.height + 12; width: parent.width - 32; spacing: 10
        Seg { value: l.mode; items: [{k: "chorus", t: "З приспіву"}, {k: "start", t: "З початку"}, {k: "custom", t: "Свій відрізок"}]; onPicked: k => l.mode = k }
        Column { visible: l.mode === "custom" && !!l.pick && l.d > 0; width: parent.width; spacing: 7
            Rectangle { id: bar; width: parent.width; height: 40; radius: Theme.r(9); color: Theme.field
                readonly property real k: l.d > 0 ? width / l.d : 0
                Repeater { model: { const st = l.d > 300 ? 60 : l.d > 120 ? 30 : l.d > 40 ? 10 : 5; return Math.max(0, Math.ceil(l.d / st) - 1) } Rectangle { required property int index; readonly property real st: l.d > 300 ? 60 : l.d > 120 ? 30 : l.d > 40 ? 10 : 5; x: (index + 1) * st * bar.k; width: 1; height: bar.height; color: Theme.line } }
                Rectangle { x: l.a * bar.k; width: Math.max(8, (l.b - l.a) * bar.k); height: parent.height; radius: Theme.r(8); color: Theme.a(Theme.accent, .34); border.color: Theme.accent; border.width: 1.5
                    Repeater { model: 2; Rectangle { required property int index; x: index ? parent.width - 5 : 1; y: 9; width: 4; height: 22; radius: Theme.r(2); color: Theme.link } } }
                Rectangle { visible: ap.playing; x: ap.position / 1000 * bar.k; width: 2; height: parent.height; color: Theme.text }
                MouseArea { anchors { fill: parent; leftMargin: -6; rightMargin: -6 } hoverEnabled: true; preventStealing: true; property string h; property real x0;
                    function side(x) { const p = l.a * bar.k, q = l.b * bar.k, n = q - p > 30 ? 9 : 0; return x > p - 10 && x < p + n ? "l" : x < q + 10 && x > q - n ? "r" : "m" }   // вузький відрізок тягнуть за середину property real a0; property real b0
                    cursorShape: side(mouseX - 6) === "m" ? Qt.OpenHandCursor : Qt.SizeHorCursor
                    onPressed: e => { const x = e.x - 6; x0 = x; a0 = l.a; b0 = l.b; h = side(x)
                        if (h === "m" && (x < l.a * bar.k || x > l.b * bar.k)) { const n = l.b - l.a, s = Math.max(0, Math.min(l.d - n, x / bar.k - n / 2)); l.setCut(s, s + n); a0 = l.a; b0 = l.b } }
                    onPositionChanged: e => { if (!pressed) return; const t = (e.x - 6 - x0) / bar.k; if (h === "l") l.setCut(Math.max(b0 - (l.vd || l.d), Math.min(a0 + t, b0 - 1)), b0); else if (h === "r") l.setCut(a0, b0 + t); else { const n = b0 - a0, s = Math.max(0, Math.min(l.d - n, a0 + t)); l.setCut(s, s + n) } }
                    onReleased: if (l.on) l.run() } }
            Row { spacing: 8; Txt { height: 32; text: "з"; color: Theme.muted; font.pixelSize: 13 }
                Field { width: 74; text: l.mmss(l.a); onAccepted: { const v = l.parse(text), n = l.b - l.a; if (!isNaN(v)) l.setCut(v, l.b > v && l.b - v <= l.vd ? l.b : v + n); text = Qt.binding(() => l.mmss(l.a)); input.focus = false } }
                Txt { height: 32; text: "по"; color: Theme.muted; font.pixelSize: 13 }
                Field { width: 74; text: l.mmss(l.b); onAccepted: { const v = l.parse(text), n = l.b - l.a; if (!isNaN(v)) l.setCut(v - l.a <= l.vd && v > l.a ? l.a : Math.max(0, v - n), v); text = Qt.binding(() => l.mmss(l.b)); input.focus = false } }
                Txt { height: 32; font.pixelSize: 12; color: Theme.muted; text: (l.b - l.a).toFixed(1).replace(".", ",") + " с" + (l.vd && l.b - l.a < l.vd - .3 ? ", далі " + (l.vd - l.b + l.a).toFixed(1).replace(".", ",") + " с тиші" : "") } } }
        Btn { visible: !!l.pick; width: parent.width; implicitHeight: 38; kind: "acc"; enabled: !l.busy; text: "Накласти: " + (l.pick ? l.pick.t : ""); onClicked: l.put() }
        Field { width: parent.width; icon: "search"; hint: "Пісня чи звук"; onEdited: t => l.find = t }
    }
    ListView {
        id: lv
        x: 10; y: top.y + top.height + 8; width: parent.width - 20; height: parent.height - y - 8; clip: true; model: l.view; boundsBehavior: Flickable.StopAtBounds
        section.property: "modelData.src"
        delegate: Column { id: dl; required property var modelData; required property int index; width: lv.width - 8
            Txt { visible: dl.index === 0 || l.view[dl.index - 1].src !== dl.modelData.src; height: 28; leftPadding: 6; text: dl.modelData.src === "sounds" ? "ПАПКА «" + l.dir.toUpperCase() + "»" : "ПІСНІ З ПАПКИ"; font.pixelSize: 11; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: Theme.muted }
            Rectangle { readonly property bool cur: !!l.pick && l.pick.id === dl.modelData.id; width: parent.width; height: 46; radius: Theme.r(9); color: cur ? Theme.a(Theme.accent, .22) : lh.hovered ? Theme.a(Theme.text, .06) : "transparent"
                HoverHandler { id: lh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: parent.cur ? (l.on ? l.halt() : l.run()) : l.take(dl.modelData) }
                Song { x: 6; y: -1; width: parent.width - 14; side: 36; m: Object.assign({}, dl.modelData, {u: ""}) } } }
    }
    Bar { view: lv; visible: lv.visibleArea.heightRatio < .999 }
    Busy { anchors.fill: parent; radius: Theme.r(15); job: l.busy ? {label: "Накладаю звук…", step: "Картинка не змінюється"} : null }
}
