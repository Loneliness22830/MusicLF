import QtQuick

// Плеєр: ліворуч — що грає, праворуч — список. Музика грає й на інших вкладках
Item {
    id: p
    property var items: []
    property bool loaded: false
    property string src: App.pref("pl_src", "queue")
    property string flt: App.pref("pl_flt", "all")
    property string sort: App.pref("pl_sort", "list")
    property string find: ""
    property var view: []
    property var coverCache: ({})
    property bool coverBusy: false
    property int coverEpoch: 0
    readonly property bool currentPage: App.page === "player" && backend.shown
    readonly property bool normalView: currentPage && !App.playerFocus
    readonly property bool normalListVisible: normalView && !big && (!lyr || split)
    property real normalScroll: 0
    property bool restoringScroll: false
    onNormalListVisibleChanged: {
        if(normalListVisible){restoringScroll=true;restoreScroll.restart()}
        else {restoreScroll.stop();restoringScroll=false}
    }
    Timer {
        id:restoreScroll;interval:1
        onTriggered:{
            if(p.normalListVisible && list){
                list.forceLayout()
                list.contentY=Math.max(0,Math.min(p.normalScroll,list.contentHeight-list.height))
            }
            p.restoringScroll=false
        }
    }
    readonly property var activeList: !currentPage ? null : App.playerFocus ? (focusView.item ? focusView.item.trackList : null) : (normalListVisible ? list : null)
    readonly property real activeRowHeight: App.playerFocus ? 60 : 54
    onActiveListChanged: if (activeList) requestCovers(1)
    readonly property string activeCover: dk ? dk.currentCover : ""
    function coverFor(t) {
        return t ? (coverCache[t.p] !== undefined ? coverCache[t.p] : t.c || "") : ""
    }
    function requestCovers(delay) {
        if (!activeList || !App.visualActive || !activeList.visible || coverBusy) return
        coverTimer.interval=delay || 100
        coverTimer.restart()
    }
    function visibleCovers() {
        const lv=activeList, row=activeRowHeight
        if (!App.visualActive || !lv || !lv.visible || coverBusy || !view.length) return
        const y=Math.max(0,lv.contentY-lv.originY), i=Math.max(0,Math.floor(y/row)-2)
        const end=Math.min(view.length,i+Math.ceil(lv.height/row)+6)
        const todo=[]
        for(let k=i;k<end && todo.length<32;k++){
            const x=view[k]
            if(x.p && !x.c && coverCache[x.p]===undefined)todo.push(x.p)
        }
        if(!todo.length)return
        const epoch=coverEpoch
        coverBusy=true
        App.call("pl",{op:"covers",paths:todo},r=>{
            if (!p) return
            coverBusy=false
            if(epoch===coverEpoch && r.ok) coverCache=Object.assign({},coverCache,r.covers || {})
            if(App.visualActive && activeList && activeList.visible && (r.ok || epoch!==coverEpoch))requestCovers(epoch!==coverEpoch?100:r.pending && r.pending.length?620:100)
        }, p)
    }
    Timer { id: coverTimer; interval:100; onTriggered:p.visibleCovers() }
    Connections { target: App; function onVisualActiveChanged() { if(App.visualActive)p.requestCovers(1);else coverTimer.stop() } }
    property string ask: ""            // яку пісню питаємо, чи видалити
    property bool askAll: false        // питаємо, чи прибрати вибрані копії
    property bool picking: false       // режим вибору кількох
    property var picks: ({})           // вибрані: шлях → true
    property int last: -1              // останній натиснутий рядок (для Shift)
    readonly property int picked: Object.keys(picks).length
    readonly property bool allOn: view.length > 0 && view.every(x => picks[x.p])
    function pick(i, range) { const o = Object.assign({}, picks), t = view[i], on = !o[t.p]
        const a = range && last >= 0 ? Math.min(last, i) : i, b = range && last >= 0 ? Math.max(last, i) : i
        for (let n = a; n <= b && n < view.length; n++) { if (range || on) o[view[n].p] = true; else delete o[view[n].p] }
        picks = o; last = i; askAll = false }
    function pickAll() { const o = allOn ? {} : Object.assign({}, picks); if (!allOn) for (const x of view) o[x.p] = true; picks = o; askAll = false }
    function stopPick() { picking = false; picks = ({}); last = -1; askAll = false }
    function many(op) { const ps = Object.keys(picks); askAll = false; busyCut = "*"; App.call("pl", {op: op, ps: ps, src: src}, r => { busyCut = ""; if (r.items && r.src === src) { stopPick(); take(r) } }, p) }
    property int cuts: 0               // скільки пісень у папці «Для монтажу»
    property bool words: App.pref("pl_words", false)      // показувати текст пісні
    property bool big: false                              // текст на всю вкладку
    readonly property bool lyr: words && !!cur           // нічого не грає — лишається список, щоб було з чого вибрати
    readonly property bool split: lyr && width > 1560   // широке вікно: список і текст поруч
    onLyrChanged: if (!lyr) big = false
    function toggleWords() { words = !words; big = false; App.setPref("pl_words", words); forceActiveFocus() }
    property string busyCut: ""        // яка пісня зараз копіюється
    function cut(t) { if (!t || busyCut || t.k === "cut") return; busyCut = t.p; App.call("pl", {op: isCut(t) ? "uncut" : "cut", p: t.p, src: src}, r => { busyCut = ""; if (r.items && r.src === src) take(r) }, p) }
    function isCut(t) { const i = items.find(x => x.p === t.p); return i ? i.m : !!t.m }
    readonly property var dk: App.deck
    readonly property var cur: dk ? dk.track : null
    readonly property string key: src + "|" + flt + "|" + sort
    readonly property var sorts: [{k: "list", t: "Як у списку"}, {k: "title", t: "Назва А–Я"}, {k: "artist", t: "Виконавець А–Я"}, {k: "long", t: "Довші спершу"}, {k: "short", t: "Коротші спершу"}, {k: "rev", t: "Навпаки"}]
    function load() { loaded = false; App.open("pl", {src: src}, r => { if (r.ok && r.src === src) take(r) }, null, p) }
    function take(r) { ++coverEpoch; coverCache=({}); items = r.items; cuts = r.cut || 0; loaded = true; ask = ""; askAll = false; const lv = activeList, y = lv ? lv.contentY : 0; fill(); if(lv){lv.forceLayout();lv.contentY = Math.max(0, Math.min(y, lv.contentHeight - lv.height))} requestCovers(1) }
    function fill() {
        const f = find.toLowerCase(), c = (a, b) => a.localeCompare(b, "uk")
        let v = items.filter(x => (flt === "all" || (flt === "8d") === x.e8) && (!f || (x.t + " " + x.a + " " + x.s + " " + (x.o || "")).toLowerCase().includes(f)))
        if (sort === "rev") v.reverse(); else if (sort !== "list") v = v.slice().sort({title: (a, b) => c(a.t, b.t), artist: (a, b) => c(a.a || "яяя", b.a || "яяя") || c(a.t, b.t), long: (a, b) => b.d - a.d, short: (a, b) => (a.d || 1e9) - (b.d || 1e9)}[sort])
        view = v
        requestCovers(100)
    }
    function play(i) { const t = view[i]; if (cur && t && cur.u === t.u) dk.toggle(); else if(t) App.playList(view.map(x=>Object.assign({},x,{c:coverFor(x)})), i, key) }
    function sure(t) { return t.k === "cut" ? "Прибрати копію? Сама пісня лишиться" : t.k === "queue" && t.n <= 1 ? "Це єдина пісня поста. Видалити?" : t.k === "done" ? "Прибрати з архіву? У каналі пісня лишиться" : "Видалити в кошик на тиждень?" }
    onSrcChanged: { stopPick(); normalScroll=0; if(activeList)activeList.positionViewAtBeginning(); App.setPref("pl_src", src); if (up) load() }
    onFltChanged: { last = -1; App.setPref("pl_flt", flt); fill() }
    onSortChanged: { last = -1; App.setPref("pl_sort", sort); fill() }
    onFindChanged: { last = -1; searchLater.restart() }
    Timer { id:searchLater; interval:100; onTriggered:p.fill() }
    property bool up: false
    Component.onCompleted: { up = true; load(); forceActiveFocus() }
    Component.onDestruction: App.cancelCalls(p)
    focus: true
    Keys.onSpacePressed: e => { if(App.playerFocus){e.accepted=false;return} if (dk && dk.track) dk.toggle(); else play(0) }
    Keys.onPressed: e => { if(App.playerFocus){e.accepted=false;return} if (big && e.key === Qt.Key_Escape) { big = false; e.accepted = true; return }
        if ((e.key === Qt.Key_T || e.key === 0x0415) && !e.modifiers) { toggleWords(); e.accepted = true; return }
        if (picking && e.key === Qt.Key_Escape) { stopPick(); e.accepted = true; return }
        if ((e.key === Qt.Key_A || e.key === 0x0424) && (e.modifiers & Qt.ControlModifier) && view.length) { picking = true; pickAll(); e.accepted = true; return }
        if (!dk || !dk.track) return; if ((e.key === Qt.Key_M || e.key === 0x042C) && !e.modifiers) { cut(dk.track); e.accepted = true; return } const sh = e.modifiers & Qt.ShiftModifier
        if (e.key === Qt.Key_Right) { sh ? dk.next(false) : dk.seek(Math.min(.999, (dk.pos + 5) / Math.max(1, dk.len))); e.accepted = true } else if (e.key === Qt.Key_Left) { sh ? dk.prev() : dk.seek(Math.max(0, (dk.pos - 5) / Math.max(1, dk.len))); e.accepted = true } }

    component Round: Rectangle { id: rb; property string icon; property bool big: false; property bool on: false; property string tip; property string mark; signal clicked()
        width: big ? 60 : 40; height: width; radius: Theme.r(width / 2); color:big?(rh.hovered?Qt.lighter(Theme.accent,1.14):Theme.accent):Theme.clay?(rh.hovered?Theme.fill:Theme.btn):rh.hovered?Theme.fill:"transparent"
        scale: hit.pressed ? .92 : rh.hovered ? 1.055 : 1
        Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 125; easing.type: Easing.OutCubic } }
        Loader {anchors.fill:parent;active:Theme.clay && rb.visible;sourceComponent:Relief {tint:rb.color;round:rb.radius;depth:2;inset:hit.pressed}}
        PulseLight { visible: rb.big; hot: rh.hovered }
        Icon { anchors.centerIn: parent; name: rb.icon; size: rb.big ? 28 : 20; color: rb.big ? Theme.on : rb.on ? Theme.link : rh.hovered ? Theme.text : Theme.muted }
        Txt { visible: !!rb.mark; x: parent.width - 14; y: 3; text: rb.mark; font.pixelSize: 10; font.weight: 700; color: Theme.link }
        Rectangle { visible: rb.on; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 5; width: 4; height: 4; radius: Theme.r(2); color: Theme.link }
        HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor } TapHandler { id: hit; onTapped: rb.clicked() } Tip { text: rb.tip; shown: rh.hovered } }

    Binding { target:App; property:"playerWaveShown"; value:playerHead.waveShown }
    Head {
        id:playerHead
        visible: p.normalView && !p.big
        audioReactive: !!p.dk && !!p.cur && p.dk.waveVisible && !p.big
        audioPlaying: !!p.dk && p.dk.waveRunning && !p.big
        x: 34; y: 26; width: parent.width - 68; title: "Плеєр"; sub: "Пробіл — пауза, ← → — перемотати на 5 секунд, Shift + ← → — попередня й наступна, T — текст, M — копія для монтажу"
        Drop {
            objectName: "playerAudioOutput"
            width: 230; height: 36; menuWidth: 380
            icon: "volume"; items: App.audioRoute.rows; value: App.audioPreference
            text: (App.audioRoute.missing ? "Тимчасово: " : "Звук: ") + App.audioRoute.name
            tip: App.audioRoute.missing
                 ? "Обраний пристрій від’єднано. Тимчасово: " + App.audioRoute.name + ". Після підключення його буде відновлено."
                 : (App.audioPreference ? "Обраний вихід: " : "Системний вихід: ") + App.audioRoute.name + ". Натисни, щоб змінити."
            onPicked: k => { App.setAudioOutput(k); p.forceActiveFocus() }
        }
        Btn { objectName: "playerFullscreenButton"; icon: "expand"; text: p.width>=1150?"На весь екран":""; implicitHeight: 36; tip: "Повноекранний плеєр (F11)"; onClicked: App.togglePlayerFocus() }
        Btn { icon: "refresh"; implicitHeight: 36; tip: "Оновити список"; onClicked: p.load() }
    }

    // ---- що грає ----
    Item {
        id: now
        visible: p.normalView && !p.big
        x: 34; y: 108; width: Math.max(270, Math.min(360, parent.width * .28)); height: parent.height - y - 26
        readonly property real art: Math.max(120, Math.min(width - 48, height - 314 - acts.height))
        Card {
            anchors.fill: parent; radius: Theme.r(16)
            from: Theme.pulse ? Theme.mix(Theme.card, Theme.violet, Theme.dark ? .17 : .07) : Theme.card
            to: Theme.card2
        }
        RoundImg { anchors { fill: parent; margins: 1 } radius: Theme.r(15); soft: true; opacity: Theme.dark ? .34 : .22; source: now.visible ? p.activeCover : ""; visible: !!p.activeCover }
        Column {
            x: 24; y: Theme.pulse ? Math.max(24, Math.min(68, (now.height - height) / 2)) : 24
            width: parent.width - 48; spacing: 0
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: now.art; height: width; radius: Theme.r(16); color: Theme.box
                Icon { anchors.centerIn: parent; name: "note"; size: 60; color: Theme.faint; weight: 1.1; visible: !ac.ready }
                RoundImg { id: ac; songTitle: p.cur && p.cur.t || "Music L.F."; anchors.fill: parent; radius: Theme.r(16); source: now.visible ? p.activeCover : "" } }
            Item { width: 1; height: 18 }
            Txt { width: parent.width; text: p.cur ? p.cur.t : "Нічого не грає"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; horizontalAlignment: Text.AlignHCenter }
            Txt { width: parent.width; topPadding: 3; text: p.cur ? p.cur.a || " " : "Обери пісню праворуч"; color: Theme.muted; horizontalAlignment: Text.AlignHCenter }
            Txt { width: parent.width; topPadding: 3; text: p.cur ? p.cur.s : " "; color: Theme.link; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter }
            Item { width: 1; height: 14 }
            Slide { width: parent.width; value: p.dk && p.dk.len ? p.dk.pos / p.dk.len : 0; onDone: v => { if (p.dk) p.dk.seek(v) } }
            Item { width: parent.width; height: 18; Txt { text: p.dk && p.dk.preparing ? "Готую файл…" : App.dur(p.dk ? p.dk.pos : 0); font.pixelSize: 12; color: Theme.muted } Txt { anchors.right: parent.right; text: App.dur(p.dk ? p.dk.len : 0); font.pixelSize: 12; color: Theme.muted } }
            Item { width: 1; height: 8 }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "shuffle"; on: !!p.dk && p.dk.shuffle; tip: "Навмання"; onClicked: if (p.dk) p.dk.setShuffle(!p.dk.shuffle) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "prev"; tip: "Попередня"; onClicked: if (p.dk) p.dk.prev() }
                Round { big: true; icon: p.dk && p.dk.activePlay ? "pause" : "play"; onClicked: if (p.cur) p.dk.toggle(); else p.play(0) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "next"; tip: "Наступна"; onClicked: if (p.dk) p.dk.next(false) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "repeat"; on: !p.dk || p.dk.repeat > 0; mark: p.dk && p.dk.repeat === 2 ? "1" : ""; tip: ["Без повтору", "Повторювати весь список", "Повторювати одну"][p.dk ? p.dk.repeat : 1]; onClicked: if (p.dk) p.dk.setRepeat((p.dk.repeat + 1) % 3) } }
            Item { width: 1; height: 10 }
            Flow { id: acts; readonly property real paddingX: Theme.pulse && parent.width < 257 ? 7 : 13
                anchors.horizontalCenter: parent.horizontalCenter; spacing: 8; width: Math.min(parent.width, wb.width + 8 + (cb.visible ? cb.width : 0))
            Btn { id: wb; pad: acts.paddingX; visible: !!p.cur; icon: "mic"; kind: p.words ? "acc" : "solid"; text: "Текст"; tip: p.words ? "Сховати текст (T)" : "Текст пісні в такт музиці (T)"; onClicked: p.toggleWords() }
            Btn { id: cb; pad: acts.paddingX; visible: !!p.cur && p.cur.k !== "cut"; readonly property bool has: !!p.cur && p.items.length >= 0 && p.isCut(p.cur); enabled: !p.busyCut
                icon: has ? "check" : "scissors"; kind: "solid"; text: has ? "Є для монтажу" : "Для монтажу"; tip: has ? "Копія вже в папці. Натисни, щоб прибрати її" : "Скопіювати в папку «Для монтажу» під старою назвою (M)"; onClicked: { p.cut(p.cur); p.forceActiveFocus() } } }
            Item { width: 1; height: 10 }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 10; Icon { anchors.verticalCenter: parent.verticalCenter; name: App.vol > 0 ? "volume" : "mute"; size: 17; color: Theme.muted } Slide { width: 130; value: App.vol; fill: Theme.muted; onMoved: v => App.vol = v; onDone: v => App.setVol(v) } }
        }
    }

    // ---- список ----
    Item {
        id: box
        visible: p.normalListVisible
        readonly property real room: parent.width - x - 34
        x: now.x + now.width + 14; y: 108; width: p.split ? Math.round(room * .52) : room; height: now.height
        Card { anchors.fill: parent; radius: Theme.r(16); }
        Flow { id: bar; x: 14; y: 12; width: parent.width - 28; spacing: 9
            Seg { value: p.src; items: [{k: "queue", t: "Черга"}, {k: "music", t: "Папка"}, {k: "done", t: "Опубліковані"}, {k: "all", t: "Усе"}, {k: "cut", t: p.cuts ? "Для монтажу " + p.cuts : "Для монтажу"}]; onPicked: k => p.src = k }
            Seg { value: p.flt; items: [{k: "all", t: "Усі"}, {k: "no8d", t: "Без 8D"}, {k: "8d", t: "8D"}]; onPicked: k => p.flt = k }
            Drop { value: p.sort; items: p.sorts; tip: "Порядок"; onPicked: k => p.sort = k }
            Field { icon: "search"; hint: "Пісня чи виконавець"; width: 190; text: p.find; onEdited: t => p.find = t; onAccepted: p.forceActiveFocus() }
            Btn { visible: p.src === "cut"; icon: "files"; text: "Відкрити папку"; onClicked: App.call("pl", {op: "cut_open", src: p.src}) }
            Btn { visible: !p.picking && p.view.length > 1; icon: "check"; text: "Вибрати кілька"; tip: "Позначити кілька пісень і скопіювати всі разом"; onClicked: { p.picking = true; p.forceActiveFocus() } }
            Btn { visible: p.picking; text: p.allOn ? "Зняти всі" : "Усі показані"; tip: "Ctrl + A"; onClicked: p.pickAll() }
            Btn { visible: p.picking && !p.askAll; enabled: p.picked > 0 && !p.busyCut; kind: "acc"; icon: p.src === "cut" ? "trash" : "scissors"; text: (p.src === "cut" ? "Прибрати копії" : "Для монтажу") + (p.picked ? " · " + p.picked : ""); onClicked: p.src === "cut" ? p.askAll = true : p.many("cut_all") }
            Row { visible: p.askAll; spacing: 8; Txt { height: 32; text: "Прибрати " + p.picked + " " + App.plural(p.picked, "копію", "копії", "копій") + "?"; font.weight: 600 } Btn { text: "Так"; kind: "redfill"; onClicked: p.many("uncut_all") } Btn { text: "Ні"; kind: "ghost"; onClicked: p.askAll = false } }
            Btn { visible: p.picking; kind: "ghost"; text: "Скасувати"; tip: "Esc"; onClicked: p.stopPick() }
            Row { visible: p.busyCut === "*"; spacing: 8; Spin { anchors.verticalCenter: parent.verticalCenter } Txt { height: 32; text: "Копіюю…"; color: Theme.muted } } }
        Rectangle { id: hr; y: bar.y + bar.height + 11; width: parent.width; height: 1; color: Theme.line }
        Txt { anchors { right: parent.right; rightMargin: 18 } y: 12; height: 32; visible: box.width > 860; text: p.view.length === p.items.length ? App.num(p.items.length) : p.view.length + " із " + p.items.length; color: Theme.muted; font.pixelSize: 13 }
        ListView {
            id: list
            objectName: "playerTrackList"
            onContentYChanged:{if(p.normalListVisible&&!p.restoringScroll)p.normalScroll=contentY;p.requestCovers(100)}
            onHeightChanged:p.requestCovers(100)
            onVisibleChanged:if(visible)p.requestCovers(100)
            x: 8; y: hr.y + 5; width: parent.width - 16; height: parent.height - y - 8; clip: true; boundsBehavior: Flickable.StopAtBounds; model: p.normalListVisible ? p.view : []; cacheBuffer: 54; bottomMargin: 6
            delegate: Rectangle {
                id: r
                required property var modelData; required property int index
                readonly property bool on: !!p.cur && p.cur.u === modelData.u
                readonly property bool asked: p.ask === modelData.p
                readonly property bool sel: p.picking && !!p.picks[modelData.p]
                width: list.width - 10; height: 54; radius: Theme.r(11); color: sel ? Theme.a(Theme.accent, Theme.dark ? .13 : .28) : on ? Theme.a(Theme.accent, Theme.pulse ? .23 : .18) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"
                border.width: Theme.pulse && on ? 1 : 0; border.color: Theme.a(Theme.violet, .56)
                HoverHandler { id: rh }
                TapHandler { enabled: !r.asked; onTapped: pt => { if (p.picking && pt.position.x > 44 && pt.position.x < 88) p.play(r.index); else if (p.picking) p.pick(r.index, !!(point.modifiers & Qt.ShiftModifier)); else p.play(r.index); p.forceActiveFocus() } }
                Rectangle { visible: p.picking; x: 13; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; color: r.sel ? Theme.accent : Theme.box; border.color: Theme.text; Icon { anchors.centerIn: parent; visible: r.sel; name: "check"; size: 14; color: Theme.on } }
                Txt { visible: !p.picking && !r.on && !rh.hovered; width: 44; height: parent.height; horizontalAlignment: Text.AlignHCenter; text: r.index + 1; font.pixelSize: 12; color: Theme.muted }
                Icon { visible: !p.picking && !r.on && rh.hovered; x: 14; anchors.verticalCenter: parent.verticalCenter; name: "play"; size: 17 }
                Row { visible: r.on && !p.picking; x: 15; spacing: 2.5; height: parent.height; Repeater { model: 3; Rectangle { required property int index; width: 3; radius: Theme.r(1.5); color: Theme.pulse ? Theme.accent2 : Theme.link; anchors.verticalCenter: parent.verticalCenter
                    height: Theme.pulse ? [8, 15, 11][index] : 5
                    SequentialAnimation on height { running: r.on && !!p.dk && p.dk.playing && Theme.motion; loops: Animation.Infinite; NumberAnimation { to: 16; duration: 330 + index * 90 } NumberAnimation { to: 5; duration: 360 + index * 70 } } } } }
                Rectangle { x: 44; y: 6; width: 42; height: 42; radius: Theme.r(8); color: Theme.box; Icon { anchors.centerIn: parent; visible: !cv.ready; name: "note"; size: 18; color: Theme.faint } RoundImg { id: cv; songTitle: r.modelData.t || ""; anchors.fill: parent; radius: Theme.r(8); source: p.coverFor(r.modelData) }
                    Rectangle { visible: p.picking && rh.hovered; anchors.fill: parent; color: "#99000000"; Icon { anchors.centerIn: parent; name: r.on && !!p.dk && p.dk.playing ? "pause" : "play"; size: 18; color: "white" } } }
                Column { x: 98; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 98 - rt.width - 14
                    Row { spacing: 7; Txt { text: r.modelData.t; font.weight: 600; width: Math.min(implicitWidth, r.width - 150 - rt.width); color: r.on ? Theme.link : Theme.text } Tag { visible: r.modelData.e8; text: "8D"; ink: Theme.link; anchors.verticalCenter: parent.verticalCenter } }
                    Txt { width: parent.width; text: r.modelData.o ? "було: " + r.modelData.o : r.modelData.a; color: Theme.muted; font.pixelSize: 13; visible: !!text } }
                Row { id: rt; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 12
                    Txt { visible: !r.asked && box.width > 640; anchors.verticalCenter: parent.verticalCenter; text: r.modelData.s; font.pixelSize: 12; color: Theme.muted }
                    Txt { visible: !r.asked; anchors.verticalCenter: parent.verticalCenter; width: 38; horizontalAlignment: Text.AlignRight; text: r.modelData.d ? App.dur(r.modelData.d) : ""; font.pixelSize: 13; color: Theme.muted }
                    Txt { visible: r.asked; anchors.verticalCenter: parent.verticalCenter; text: r.asked ? p.sure(r.modelData) : ""; font.pixelSize: 13; font.weight: 500 }
                    Btn { visible: r.asked; text: "Так"; kind: "redfill"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const m = r.modelData; p.ask = ""; if (p.dk) p.dk.drop(m.u); App.call("pl", {op: m.k === "cut" ? "uncut" : "trash", p: m.p, src: p.src}, x => { if (x.items) p.take(x) }, p) } }
                    Btn { visible: r.asked; text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: p.ask = "" }
                    Tag { visible: p.picking && r.modelData.m && r.modelData.k !== "cut"; text: "Є копія"; anchors.verticalCenter: parent.verticalCenter }
                    Btn { visible: !r.asked && !p.picking && r.modelData.k !== "cut"; implicitWidth: 32; implicitHeight: 32; anchors.verticalCenter: parent.verticalCenter; enabled: !p.busyCut; kind: r.modelData.m ? "acc" : rh.hovered ? "solid" : "ghost"; icon: r.modelData.m ? "check" : "scissors"; tip: r.modelData.m ? "Є в папці «Для монтажу». Натисни, щоб прибрати копію" : "Копія для монтажу: " + (r.modelData.o || r.modelData.t); onClicked: p.cut(r.modelData) }
                    Drop { visible: !r.asked && !p.picking; plain: true; icon: "more"; menuWidth: 240
                        items: [{k: "next", t: "Грати наступною", icon: "next"}, {k: "copy", t: "Скопіювати назву", icon: "copy"}, {k: "reveal", t: "Показати в папці", icon: "files"}].concat(r.modelData.k === "tg" ? [] : [{k: "del", t: "Видалити", icon: "trash", bad: true}])
                        onPicked: k => { const m = r.modelData; if (k === "next") { if (p.cur) { p.dk.playNext(m); App.toast("Заграє після поточної: " + m.t, "") } else p.play(r.index) } else if (k === "copy") { const t = (m.a ? m.a + " — " : "") + m.t; backend.copy(t); App.toast("Скопійовано: " + t, "") } else if (k === "reveal") App.call("pl", {op: "reveal", p: m.p, src: p.src}); else p.ask = m.p } } }
            }
        }
        Bar { view: list; visible: list.visibleArea.heightRatio < .999 }
        Txt { visible: p.loaded && !p.view.length; anchors.centerIn: list; color: Theme.muted; text: p.items.length ? "Нічого не знайдено" : ({queue: "У черзі й у Telegram пісень поки немає", music: "У папці music пісень поки немає", done: "Опублікованих постів із піснями ще немає", all: "Пісень поки немає", cut: "Тут будуть копії пісень для монтажу.\nСлухай пісні в інших списках і тисни на ножиці"})[p.src] }
        Spin { visible: !p.loaded; anchors.centerIn: list }
    }
    // ---- текст пісні ----
    Loader { active: p.normalView && p.lyr; x: p.big ? 34 : p.split ? box.x + box.width + 14 : box.x; y: p.big ? 26 : 108; width: parent.width - x - 34; height: parent.height - y - 26
        sourceComponent: Lyrics { objectName:"normalLyrics"; track: p.cur; dk: p.dk; big: p.big; onGrow: { p.big = !p.big; p.forceActiveFocus() } onHide: p.toggleWords() } }

    Loader {
        id: focusView
        objectName: "playerFocusLoader"
        anchors.fill: parent
        active: p.currentPage && App.playerFocus
        sourceComponent: PlayerFocus { host: p }
        onLoaded: item.forceActiveFocus()
        onActiveChanged: if(!active && p.normalView){p.forceActiveFocus();p.requestCovers(1)}
    }
    Connections { target: p.dk; function onTrackChanged() { const i = p.view.findIndex(x => p.cur && x.u === p.cur.u); if (i >= 0 && p.activeList) p.activeList.positionViewAtIndex(i, ListView.Contain) } }
}
