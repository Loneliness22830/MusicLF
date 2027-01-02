import QtQuick
import QtQuick.Effects

// Текст пісні, що біжить у такт. У кожного стилю програми свій характер: плакатний блок, світіння, бульбашка чату, скло…
Item {
    id: ly
    property var track: null
    property var dk: null
    property bool big: false
    property bool immersive: false
    property bool centerLyrics: false
    readonly property bool ownTransport: big && !immersive
    signal grow()
    signal hide()

    // ---- характер за стилем ----
    readonly property string look: Theme.look
    readonly property var kinds: ({
        brut: {px: 34, w: Theme.hw, caps: true, plate: true, gap: 6}, orbit: {px: 27, w: 300, on: 400, line: true, gap: 16}, neon: {px: 27, w: 400, on: 600, glow: true, gap: 14},
        ocean: {px: 27, w: 700, gap: 14}, dusk: {px: 27, w: 700, gap: 14}, glass: {px: 26, w: 600, on: 700, gap: 14, pane: true}, space: {px: 27, w: 700, gap: 14, cover: true},
        telegram: {px: 20, w: 400, on: 500, bubble: true, gap: 8}, future: {px: 25, w: 400, on: 500, gap: 18, mid: true}, classic: {px: 25, w: 600, on: 700, bar: true, gap: 14}})
    readonly property var kind: immersive
        ? ({px: 30, w: 600, on: 700, gap: centerLyrics ? 20 : 14, mid: centerLyrics})
        : kinds[look] || kinds.classic
    readonly property int px: Math.round(kind.px * (immersive ? (centerLyrics ? Math.max(1.06, Math.min(1.8, Math.min(width/720,height/370))) : width < 560 ? .83 : 1.05) : big ? 1.45 : width < 560 ? .82 : 1))
    readonly property string face: look === "brut" ? Theme.head : Theme.font

    // ---- дані ----
    property var d: null               // відповідь програми
    property string st: "wait"         // wait, text, music, none, offline, gone
    property var lines: []
    property real shift: 0             // підгін часу, секунди
    property bool edit: false
    property bool more: false
    property int lyricRevision: 0
    property bool pendingTrack: true
    readonly property bool sync: !!d && d.st === "text" && d.sync
    function load(op, extra) {
        pendingTrack=false
        if (!track) { st = "idle"; d = null; lines = []; return }
        const me = ly, p = track.p, rev=++lyricRevision; if (op !== "pick" && op !== "own") { st = "wait"; if (op !== "find") { d = null; lines = [] } }
        App.call("ly", Object.assign({op: op || "words", p: p}, extra || {}), r => { if (!me || !me.track || me.track.p !== p || me.lyricRevision !== rev) return; if (r.st === "skip") { pendingTrack=true; requestTrack(); return } if (!r.ok) { if (st === "wait") st = "offline"; return } d = r; shift = r.shift || 0; lines = r.lines || []; edit = false; more = false; at = -2; st = r.st; free = false; seek(true) }, ly)
    }
    // Never start a speculative lyric lookup when the user is in another
    // window. Explicit edits/searches already initiated may still finish.
    function requestTrack() {
        if(pendingTrack && visible && App.visualActive)wait.restart()
        else wait.stop()
    }
    onTrackChanged: { ++lyricRevision; pendingTrack=true; edit = false; more = false; d = null; lines = []; at = -1; st = track ? "wait" : "idle"; requestTrack() }
    onVisibleChanged: requestTrack()
    Connections { target:App; function onVisualActiveChanged(){ly.requestTrack()} }
    Timer { id: wait; interval: 250; onTriggered: if(ly.pendingTrack && ly.visible && App.visualActive)ly.load() }
    Component.onCompleted: { wait.stop(); if(visible && App.visualActive)load();else pendingTrack=true }
    Component.onDestruction: App.cancelCalls(ly)
    function nudge(v) { shift = v === 0 ? 0 : Math.round((shift + v) * 100) / 100; if (track) App.call("ly", {op: "shift", p: track.p, v: shift}); seek(false) }

    // ---- час ----
    property int at: -1                // рядок, який зараз співають
    property real now: 0
    property real base: 0
    property real stamp: 0
    readonly property real pos: dk ? dk.pos : 0
    // QMediaPlayer already reports position periodically. Between reports only
    // wake for a nearby line boundary (or for the two genuinely animated
    // progress indicators). Do not run a fixed 20 Hz timer on ordinary text.
    readonly property bool syncActive: visible && App.visualActive && sync && !edit && !more
    readonly property bool advancing: syncActive && !!dk && dk.playing
    onPosChanged: {
        base = pos; stamp = Date.now()
        if(syncActive) seek(false)
    }
    onSyncActiveChanged: {
        if(syncActive) { base=pos; stamp=Date.now(); seek(true) }
        else { tick.stop(); glide.stop(); back.stop(); free=false }
    }
    onAdvancingChanged: {
        base=pos; stamp=Date.now()
        if(syncActive) seek(false); else tick.stop()
    }
    onKindChanged: if(syncActive) seek(false)
    Timer { id: tick; objectName:"lyricsSyncTimer"; repeat:false; onTriggered:ly.seek(false) }
    function seek(jump) {
        if (!syncActive) { tick.stop(); return }
        const age=advancing?Math.max(0,Date.now()-stamp):0
        now = base + Math.min(.4,age/1000) - shift + .12
        // A steady line needs no binary search until its time range changes.
        let k=at
        if(k < -1 || k>=lines.length || (k>=0 && lines[k][0]>now) || (k+1<lines.length && lines[k+1][0]<=now)) {
            let a=0,b=lines.length-1;k=-1
            while(a<=b){const m=(a+b)>>1;if(lines[m][0]<=now){k=m;a=m+1}else b=m-1}
        }
        if(k!==at || jump){at=k;if(!free)follow(jump)}
        tick.stop()
        if(!advancing || age>=400)return
        const remaining=400-age
        const marker = k>=0 && (kind.line || !lines[k][1])
        const delay = k+1<lines.length ? Math.ceil((lines[k+1][0]-now)*1000) : Infinity
        const next=Math.min(marker?(Theme.eco?100:50):Infinity,delay)
        if(next<=remaining){tick.interval=Math.max(16,next);tick.start()}
    }
    readonly property real part: { if (at < 0 || !lines[at]) return 0; const e = at + 1 < lines.length ? lines[at + 1][0] : dk ? dk.len : now; return Math.max(0, Math.min(1, (now - lines[at][0]) / Math.max(.3, e - lines[at][0]))) }
    // ---- прокрутка: іде за піснею; покрутили самі — чекає ----
    property bool free: false
    function follow(jump) {
        glide.stop(); if (at < 0) { list.positionViewAtBeginning(); return }
        const c = list.contentY; list.positionViewAtIndex(at, ListView.Center); const to = Math.max(list.originY - list.topMargin, list.contentY + list.height * .10)
        if (jump || !Theme.motion || Math.abs(to - c) > 1600) list.contentY = to; else { list.contentY = c; glide.from = c; glide.to = to; glide.start() }
    }
    NumberAnimation { id: glide; target: list; property: "contentY"; duration: 480; easing.type: Easing.OutCubic }
    Timer { id: back; interval: 5000; onTriggered: { ly.free = false; if(ly.syncActive)ly.follow(false) } }
    Timer { id: fit; interval: 0; onTriggered: if(ly.syncActive)ly.follow(true) }
    onBigChanged: fit.restart(); onCenterLyricsChanged: fit.restart(); onWidthChanged: fit.restart(); onHeightChanged: fit.restart()

    // ---- тло ----
    Card { anchors.fill: parent; visible: !ly.immersive; radius: Theme.r(16) }
    Item { anchors { fill: parent; margins: 1 } visible: !ly.immersive && !Theme.invert && !Theme.lite; opacity: Theme.dark ? (ly.kind.cover ? .5 : .3) : .2
        RoundImg { anchors.fill: parent; radius: Theme.r(15); soft: true; source: ly.dk ? ly.dk.currentCover : ""; visible: !!ly.dk && !!ly.dk.currentCover } }
    Rectangle { anchors { fill: parent; margins: 1 } visible: !ly.immersive && !Theme.invert; radius: Theme.r(15); gradient: Gradient { GradientStop { position: 0; color: Theme.a(Theme.card, .25) } GradientStop { position: 1; color: Theme.a(Theme.card, Theme.dark ? .8 : .55) } } }

    // ---- шапка ----
    Item {
        id: hd
        x: 22; y: 9; width: parent.width - 44; height: 42
        Row { height: parent.height; spacing: 10; width: parent.width - tools.width - 12; clip: true
            Rectangle { visible: ly.big && !ly.immersive; width: 36; height: 36; radius: Theme.r(8); color: Theme.box; RoundImg { anchors.fill: parent; radius: Theme.r(8); source: ly.dk ? ly.dk.currentCover : "" } }
            Column { anchors.verticalCenter: parent.verticalCenter; width: parent.width - (ly.big && !ly.immersive ? 46 : 0)
                Txt { width: parent.width; text: ly.big && ly.track && !ly.immersive ? ly.track.t : ly.immersive ? "Слова пісні" : "Текст"; font.pixelSize: Theme.px(20, 16); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
                Txt { width: parent.width; visible: !!text; font.pixelSize: 12; color: ly.d && ly.d.loose ? Theme.warnInk : Theme.muted
                    text: !ly.d || ly.st !== "text" ? "" : ly.d.own ? "Твій текст" : (ly.d.loose ? "Інша версія пісні, час може розходитись" : ly.d.a + " — " + ly.d.t + (ly.d.fit ? " · час підігнано під швидкість" : "")) } } }
        Row { id: tools; anchors.right: parent.right; height: parent.height; spacing: 4
            Row { visible: ly.sync && !ly.edit; anchors.verticalCenter: parent.verticalCenter; spacing: 0
                Btn { icon: "minus"; kind: "ghost"; implicitWidth: 28; implicitHeight: 30; tip: "Текст поспішає? Показувати на 0,25 с пізніше"; onClicked: ly.nudge(.25) }
                Txt { width: 52; height: 30; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 12; color: ly.shift ? Theme.link : Theme.muted; text: (ly.shift > 0 ? "−" : ly.shift < 0 ? "+" : "") + Math.abs(ly.shift).toFixed(2).replace(".", ",") + " с"
                    HoverHandler { id: zh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: ly.nudge(0) } Tip { text: "Підгін часу. Натисни, щоб скинути"; shown: zh.hovered } }
                Btn { icon: "plus"; kind: "ghost"; implicitWidth: 28; implicitHeight: 30; tip: "Текст відстає? Показувати на 0,25 с раніше"; onClicked: ly.nudge(-.25) } }
            Btn { visible: !!ly.track && ly.st !== "wait" && ly.st !== "gone"; icon: "search"; kind: ly.more ? "acc" : "ghost"; implicitWidth: 32; implicitHeight: 32; anchors.verticalCenter: parent.verticalCenter; tip: "Інший варіант тексту"; onClicked: { ly.more = !ly.more; ly.edit = false } }
            Btn { visible: !!ly.track && ly.st !== "wait" && ly.st !== "gone"; icon: "pen"; kind: ly.edit ? "acc" : "ghost"; implicitWidth: 32; implicitHeight: 32; anchors.verticalCenter: parent.verticalCenter; tip: "Вставити чи поправити текст"
                onClicked: { if (ly.edit) { ly.edit = false; return } const me = ly, p = ly.track.p; App.call("ly", {op: "raw", p: p}, r => { if (me && me.track && me.track.p === p) { ly.more = false; ly.edit = true; own.text = r.text } }, ly) } }
            Btn { visible: !ly.immersive; icon: ly.big ? "minus" : "expand"; kind: "ghost"; implicitWidth: 32; implicitHeight: 32; anchors.verticalCenter: parent.verticalCenter; tip: ly.big ? "Зменшити (Esc)" : "На всю вкладку"; onClicked: ly.grow() }
            Btn { visible: !ly.immersive; icon: "close"; kind: "ghost"; implicitWidth: 32; implicitHeight: 32; anchors.verticalCenter: parent.verticalCenter; tip: "Сховати текст (T)"; onClicked: ly.hide() } }
    }

    // ---- рядки ----
    Item {
        id: stage
        x: ly.kind.mid ? (parent.width - width) / 2 : 28
        y: hd.y + hd.height + 8
        width: Math.max(0,Math.min(parent.width - 56, ly.immersive && ly.centerLyrics ? 1340 : ly.big ? 1200 : 900))
        height: Math.max(0,parent.height - y - (ly.ownTransport ? 74 : 14)); visible: ly.st === "text" && !ly.edit && !ly.more
        layer.enabled: stage.visible && !Theme.lite && !Theme.eco && !ly.immersive; layer.effect: MultiEffect { maskEnabled: true; maskSource: fade; maskThresholdMin: .5; maskSpreadAtMin: 1 }
        ListView {
            id: list
            anchors.fill: parent; clip: true; boundsBehavior: Flickable.StopAtBounds; model: ly.lines; spacing: ly.kind.gap; cacheBuffer: Math.min(480, height * .55)
            topMargin: ly.sync ? height * .30 : height * .09; bottomMargin: ly.sync ? height * .55 : 40
            onMovementStarted: { glide.stop(); if (ly.sync) { ly.free = true; back.stop() } } onMovementEnded: if (ly.free) back.restart()
            WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad; onWheel: e => { glide.stop(); if (ly.sync) { ly.free = true; back.restart() } list.contentY = Math.max(list.originY - list.topMargin, Math.min(list.originY + list.contentHeight + list.bottomMargin - list.height, list.contentY - e.angleDelta.y * .8)) } }
            delegate: Item {
                id: ln
                required property var modelData; required property int index
                readonly property bool on: ly.sync && index === ly.at
                readonly property bool past: ly.sync && index < ly.at
                readonly property bool gap: !modelData[1]                     // музика без слів
                readonly property var k: ly.kind
                readonly property bool mid: !!k.mid
                readonly property real pad: k.bubble ? 14 : k.plate ? 10 : k.bar ? 18 : k.pane ? 14 : 0
                readonly property color ink: !ly.sync ? Theme.text : k.plate && on ? Theme.on : k.bubble && on ? Theme.on : on ? (k.glow ? (Theme.dark ? "#ffffff" : Theme.link) : Theme.text) : lh.hovered ? Theme.text : Theme.mix(Theme.muted, Theme.text, .3)
                width: list.width; height: gap ? (on || !ly.sync ? 34 : ly.sync ? 22 : 12) : tx.height + (pad ? 14 : 0)
                Behavior on height { enabled: Theme.motion; NumberAnimation { duration: 200 } }
                opacity: !ly.sync || on || lh.hovered || ly.free ? 1 : ly.immersive ? (past ? .45 : Math.max(.36,.70-(index-ly.at)*.065)) : past ? .76 : Math.max(.74, 1 - (index - ly.at) * .05)
                Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 260 } }
                // плашка: лайм у «Бруталізмі», бульбашка в «Telegram», скло у «Склі»
                Rectangle { visible: !ln.gap && !!(ln.k.plate || ln.k.bubble || ln.k.pane) && (ln.on || !!ln.k.bubble); width: Math.min(ln.width, tx.contentWidth + ln.pad * 2); height: tx.height + 12; radius: ln.k.plate ? 0 : Theme.r(ln.k.bubble ? 15 : 13)
                    color: ln.k.plate ? Theme.accent : ln.k.bubble ? (ln.on ? Theme.accent : Theme.a(Theme.text, Theme.dark ? .07 : .06)) : Theme.a("#ffffff", Theme.dark ? .16 : .62); border.width: ln.k.pane || ln.k.plate && !Theme.dark ? 1 : 0; border.color: ln.k.plate ? Theme.edge : Theme.a("#ffffff", .5)
                    Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 200 } } }
                Rectangle { visible: !!ln.k.bar && !ln.gap; width: 4; radius: 2; height: ln.on ? tx.height : 0; anchors.verticalCenter: tx.verticalCenter; color: Theme.accent; Behavior on height { enabled: Theme.motion; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } } }
                Text { id: tx
                    visible: !ln.gap; x: ln.pad; y: ln.pad ? 6 : 0; width: ln.width - ln.pad * 2 - (ln.mid || ln.pad ? 0 : 20); text: ln.modelData[1]; textFormat: Text.PlainText; wrapMode: Text.Wrap
                    font.family: ly.face; font.pixelSize: ly.sync ? ly.px : Math.round(ly.px * (ly.immersive ? .84 : .72)); font.weight: ln.on && ln.k.on ? ln.k.on : ln.k.w; font.capitalization: ln.k.caps ? Font.AllUppercase : Font.MixedCase; font.wordSpacing: ln.k.caps ? 3 : 0
                    horizontalAlignment: ln.mid ? Text.AlignHCenter : Text.AlignLeft; lineHeight: ln.k.caps ? .98 : 1.12; color: ln.ink
                    transformOrigin: ln.mid ? Item.Center : Item.Left; scale: ln.on && !ln.pad && Theme.motion ? 1.03 : 1
                    Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 220 } }
                    layer.enabled: ln.on && !!ln.k.glow && Theme.dark && !Theme.lite; layer.effect: MultiEffect { shadowEnabled: true; shadowColor: Theme.accent; shadowBlur: 1; shadowScale: 1; shadowHorizontalOffset: 0; shadowVerticalOffset: 0; blurMax: 28; brightness: .05 } }
                // «Орбіта»: тонка лінія, що дотягується до кінця рядка
                Rectangle { visible: !!ln.k.line && ln.on && !ln.gap; y: tx.height + 5; width: visible ? Math.max(2, tx.contentWidth * ly.part) : 0; height: 1.5; color: Theme.accent2; Rectangle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 6; height: 6; radius: 3; color: Theme.accent2 } }
                // програш: три крапки наповнюються
                Row { visible: ln.gap && ly.sync; spacing: 9; x: ln.mid ? (ln.width - width) / 2 : ln.pad; anchors.verticalCenter: parent.verticalCenter
                    Repeater { model: 3; Rectangle { required property int index; readonly property real f: ln.on ? Math.max(0, Math.min(1, ly.part * 3 - index)) : 0; width: ln.on ? 12 : 6; height: width; radius: Theme.r(width / 2); color: ln.on ? Theme.mix(Theme.a(Theme.text, .22), Theme.link, f) : Theme.a(Theme.text, .22); scale: ln.on && f > 0 && f < 1 ? 1.2 : 1; Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 200 } } } } }
                HoverHandler { id: lh; enabled: ly.sync && !ln.gap; cursorShape: Qt.PointingHandCursor }
                TapHandler { enabled: ly.sync; onTapped: { if (!ly.dk || !ly.dk.len) return; ly.free = false; ly.dk.seek(Math.max(0, Math.min(.999, (ln.modelData[0] + ly.shift) / ly.dk.len))); if (!ly.dk.playing) ly.dk.toggle() } }
            }
            footer: Txt { visible: ly.st === "text"; width: list.width; topPadding: 26; horizontalAlignment: ly.kind.mid ? Text.AlignHCenter : Text.AlignLeft; font.pixelSize: 12; color: Theme.muted; text: ly.d && !ly.d.own ? "Текст: lrclib.net" + (ly.sync ? "" : " · для цієї пісні час рядків невідомий") : "" }
        }
    }
    Item { id: fade; width: stage.width; height: stage.height; visible: false; layer.enabled: true
        Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: .09; color: "white" } GradientStop { position: .86; color: "white" } GradientStop { position: 1; color: "transparent" } } } }
    Btn { visible: ly.free && stage.visible; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: ly.ownTransport ? 84 : 18 } icon: "note"; kind: "acc"; text: "До пісні"; onClicked: { ly.free = false; back.stop(); ly.follow(false) } }

    // ---- на всю вкладку: керування внизу ----
    Row { visible: ly.ownTransport; x: 28; anchors { bottom: parent.bottom; bottomMargin: 18 } width: parent.width - 56; spacing: 8; height: 38
        Btn { icon: "prev"; kind: "ghost"; implicitWidth: 36; implicitHeight: 36; onClicked: ly.dk.prev() }
        Btn { icon: ly.dk && ly.dk.playing ? "pause" : "play"; kind: "acc"; implicitWidth: 40; implicitHeight: 36; onClicked: ly.dk.toggle() }
        Btn { icon: "next"; kind: "ghost"; implicitWidth: 36; implicitHeight: 36; onClicked: ly.dk.next(false) }
        Txt { height: 36; width: 44; horizontalAlignment: Text.AlignRight; text: App.dur(ly.dk ? ly.dk.pos : 0); font.pixelSize: 12; color: Theme.muted }
        Slide { width: parent.width - 268; anchors.verticalCenter: parent.verticalCenter; value: ly.dk && ly.dk.len ? ly.dk.pos / ly.dk.len : 0; onDone: v => { if (ly.dk) ly.dk.seek(v) } }
        Txt { height: 36; text: App.dur(ly.dk ? ly.dk.len : 0); font.pixelSize: 12; color: Theme.muted } }

    // ---- пошук, немає тексту, немає зв'язку ----
    Column {
        visible: !stage.visible && !ly.edit; anchors.centerIn: parent; width: Math.min(460, parent.width - 60); spacing: 12
        Spin { visible: ly.st === "wait"; anchors.horizontalCenter: parent.horizontalCenter }
        Icon { visible: ly.st !== "wait" && !ly.more; anchors.horizontalCenter: parent.horizontalCenter; name: ly.st === "music" ? "note" : "mic"; size: 40; weight: 1.2; color: Theme.muted }
        Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: Theme.px(22, 17); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws
            text: ly.st === "wait" ? "Шукаю текст…" : ly.more && ly.st === "text" ? "Інший варіант" : ({music: "Тут лише музика, без слів", none: "Тексту не знайшлося", offline: "Не вдалося знайти текст", gone: "Файл пісні вже перемістили"})[ly.st] || "Увімкни пісню — тут буде її текст" }
        Txt { visible: !!text; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.muted
            text: ly.st === "offline" && ly.d ? ly.d.why : ly.st === "none" ? "Перевір назву й пошукай ще раз або встав свій текст (олівець угорі)." : "" }
        Row { visible: !!ly.track && (ly.more || ly.st === "none" || ly.st === "offline"); anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
            Field { id: ask; icon: "search"; hint: "Назва й виконавець"; width: Math.min(320, ly.width - 190); text: ly.d ? ly.d.ask : ""; onAccepted: ly.load("find", {q: ask.text}) }
            Btn { text: "Шукати"; kind: "acc"; onClicked: ly.load("find", {q: ask.text}) } }
        Column { visible: ly.st !== "wait" && (ly.more || ly.st === "none") && !!ly.d && ly.d.list.length > 0; width: parent.width; spacing: 4
            Repeater { model: ly.d ? ly.d.list.slice(0, Math.max(3, Math.floor((ly.height - 260) / 48))) : []
                Rectangle { required property var modelData; readonly property bool on: ly.d.id === modelData.id; width: parent.width; height: 44; radius: Theme.r(10); color: on ? Theme.a(Theme.accent, Theme.selK) : vh.hovered ? Theme.a(Theme.text, .07) : Theme.box; border.width: 1; border.color: Theme.line
                    Column { x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 130; Txt { width: parent.width; text: modelData.t; font.weight: 600; font.pixelSize: 13 } Txt { width: parent.width; text: modelData.a; font.pixelSize: 12; color: Theme.muted } }
                    Txt { anchors { right: parent.right; rightMargin: 12 } height: parent.height; text: (modelData.s ? "у такт · " : "без часу · ") + App.dur(modelData.d); font.pixelSize: 12; color: modelData.s ? Theme.link : Theme.muted }
                    HoverHandler { id: vh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: ly.load("pick", {id: modelData.id}) } } } }
    }

    // ---- свій текст ----
    Column { visible: ly.edit; x: 28; y: hd.y + hd.height + 14; width: parent.width - 56; spacing: 12
        Txt { width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.muted; text: "Встав текст пісні. Якщо в рядках є час, наприклад [01:12.50], він бігтиме в такт. Порожнє поле поверне знайдений текст." }
        Area { id: own; hint: "[00:12.50] Перший рядок"; least: Math.max(160, ly.height - 190); most: least }
        Row { spacing: 8; Btn { text: "Зберегти"; kind: "acc"; onClicked: ly.load("own", {text: own.text}) } Btn { text: "Скасувати"; onClicked: ly.edit = false } } }
}
