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
    property string ask: ""            // яку пісню питаємо, чи видалити
    readonly property var dk: App.deck
    readonly property var cur: dk ? dk.track : null
    readonly property string key: src + "|" + flt + "|" + sort
    readonly property var sorts: [{k: "list", t: "Як у списку"}, {k: "title", t: "Назва А–Я"}, {k: "artist", t: "Виконавець А–Я"}, {k: "long", t: "Довші спершу"}, {k: "short", t: "Коротші спершу"}, {k: "rev", t: "Навпаки"}]
    function load() { loaded = false; App.open("pl", {src: src}, r => { if (r.ok && r.src === src) take(r) }) }
    function take(r) { items = r.items; loaded = true; ask = ""; fill() }
    function fill() {
        const f = find.toLowerCase(), c = (a, b) => a.localeCompare(b, "uk")
        let v = items.filter(x => (flt === "all" || (flt === "8d") === x.e8) && (!f || (x.t + " " + x.a + " " + x.s).toLowerCase().includes(f)))
        if (sort === "rev") v.reverse(); else if (sort !== "list") v = v.slice().sort({title: (a, b) => c(a.t, b.t), artist: (a, b) => c(a.a || "яяя", b.a || "яяя") || c(a.t, b.t), long: (a, b) => b.d - a.d, short: (a, b) => (a.d || 1e9) - (b.d || 1e9)}[sort])
        view = v
    }
    function play(i) { const t = view[i]; if (cur && t && cur.u === t.u) dk.toggle(); else App.playList(view, i, key) }
    function sure(t) { return t.k === "queue" && t.n <= 1 ? "Це єдина пісня поста. Видалити?" : t.k === "done" ? "Прибрати з архіву? У каналі пісня лишиться" : "Видалити в кошик на тиждень?" }
    onSrcChanged: { App.setPref("pl_src", src); if (up) load() }
    onFltChanged: { App.setPref("pl_flt", flt); fill() }
    onSortChanged: { App.setPref("pl_sort", sort); fill() }
    onFindChanged: fill()
    property bool up: false
    Component.onCompleted: { up = true; load(); forceActiveFocus() }
    focus: true
    Keys.onSpacePressed: if (dk && dk.track) dk.toggle(); else play(0)
    Keys.onPressed: e => { if (!dk || !dk.track) return; const sh = e.modifiers & Qt.ShiftModifier
        if (e.key === Qt.Key_Right) { sh ? dk.next(false) : dk.seek(Math.min(.999, (dk.pos + 5) / Math.max(1, dk.len))); e.accepted = true } else if (e.key === Qt.Key_Left) { sh ? dk.prev() : dk.seek(Math.max(0, (dk.pos - 5) / Math.max(1, dk.len))); e.accepted = true } }

    component Round: Rectangle { id: rb; property string icon; property bool big: false; property bool on: false; property string tip; property string mark; signal clicked()
        width: big ? 60 : 40; height: width; radius: width / 2; color: big ? (rh.hovered ? Qt.lighter(Theme.accent, 1.14) : Theme.accent) : rh.hovered ? Theme.fill : "transparent"
        Icon { anchors.centerIn: parent; name: rb.icon; size: rb.big ? 28 : 20; color: rb.big ? Theme.on : rb.on ? Theme.link : rh.hovered ? Theme.text : Theme.muted }
        Txt { visible: !!rb.mark; x: parent.width - 14; y: 3; text: rb.mark; font.pixelSize: 10; font.weight: 700; color: Theme.link }
        Rectangle { visible: rb.on; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 5; width: 4; height: 4; radius: 2; color: Theme.link }
        HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: rb.clicked() } Tip { text: rb.tip; shown: rh.hovered } }

    Head {
        x: 34; y: 26; width: parent.width - 68; title: "Плеєр"; sub: "Пробіл — пауза, ← → — перемотати на 5 секунд, Shift + ← → — попередня й наступна"
        Btn { icon: "refresh"; implicitHeight: 36; tip: "Оновити список"; onClicked: p.load() }
    }

    // ---- що грає ----
    Item {
        id: now
        x: 34; y: 108; width: Math.max(270, Math.min(360, parent.width * .28)); height: parent.height - y - 26
        readonly property real art: Math.max(120, Math.min(width - 48, height - 300))
        Card { anchors.fill: parent; radius: 16; from: Theme.dark ? "#182744" : "#ffffff"; to: Theme.dark ? "#0c1322" : "#f3f7fe" }
        RoundImg { anchors { fill: parent; margins: 1 } radius: 15; soft: true; opacity: Theme.dark ? .34 : .22; source: p.cur ? p.cur.c : ""; visible: !!p.cur && !!p.cur.c }
        Column {
            x: 24; y: 24; width: parent.width - 48; spacing: 0
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: now.art; height: width; radius: 16; color: Theme.dark ? "#1a2438" : "#e6ecf6"
                Icon { anchors.centerIn: parent; name: "note"; size: 60; color: Theme.faint; weight: 1.1; visible: !ac.ready }
                RoundImg { id: ac; anchors.fill: parent; radius: 16; source: p.cur ? p.cur.c : "" } }
            Item { width: 1; height: 18 }
            Txt { width: parent.width; text: p.cur ? p.cur.t : "Нічого не грає"; font.pixelSize: 19; font.weight: 600; horizontalAlignment: Text.AlignHCenter }
            Txt { width: parent.width; topPadding: 3; text: p.cur ? p.cur.a || " " : "Обери пісню праворуч"; color: Theme.muted; horizontalAlignment: Text.AlignHCenter }
            Txt { width: parent.width; topPadding: 3; text: p.cur ? p.cur.s : " "; color: Theme.link; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter }
            Item { width: 1; height: 14 }
            Slide { width: parent.width; value: p.dk && p.dk.len ? p.dk.pos / p.dk.len : 0; onDone: v => { if (p.dk) p.dk.seek(v) } }
            Item { width: parent.width; height: 18; Txt { text: App.dur(p.dk ? p.dk.pos : 0); font.pixelSize: 12; color: Theme.muted } Txt { anchors.right: parent.right; text: App.dur(p.dk ? p.dk.len : 0); font.pixelSize: 12; color: Theme.muted } }
            Item { width: 1; height: 8 }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "shuffle"; on: !!p.dk && p.dk.shuffle; tip: "Навмання"; onClicked: if (p.dk) p.dk.setShuffle(!p.dk.shuffle) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "prev"; tip: "Попередня"; onClicked: if (p.dk) p.dk.prev() }
                Round { big: true; icon: p.dk && p.dk.playing ? "pause" : "play"; onClicked: if (p.cur) p.dk.toggle(); else p.play(0) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "next"; tip: "Наступна"; onClicked: if (p.dk) p.dk.next(false) }
                Round { anchors.verticalCenter: parent.verticalCenter; icon: "repeat"; on: !p.dk || p.dk.repeat > 0; mark: p.dk && p.dk.repeat === 2 ? "1" : ""; tip: ["Без повтору", "Повторювати весь список", "Повторювати одну"][p.dk ? p.dk.repeat : 1]; onClicked: if (p.dk) p.dk.setRepeat((p.dk.repeat + 1) % 3) } }
            Item { width: 1; height: 12 }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 10; Icon { anchors.verticalCenter: parent.verticalCenter; name: App.vol > 0 ? "volume" : "mute"; size: 17; color: Theme.muted } Slide { width: 130; value: App.vol; fill: Theme.muted; onMoved: v => App.vol = v; onDone: v => App.setVol(v) } }
        }
    }

    // ---- список ----
    Item {
        id: box
        x: now.x + now.width + 14; y: 108; width: parent.width - x - 34; height: now.height
        Card { anchors.fill: parent; radius: 16; from: Theme.dark ? "#142036" : "#ffffff"; to: Theme.dark ? "#0c1322" : "#f6f9fe" }
        Flow { id: bar; x: 14; y: 12; width: parent.width - 28; spacing: 9
            Seg { value: p.src; items: [{k: "queue", t: "Черга"}, {k: "music", t: "Папка"}, {k: "done", t: "Опубліковані"}, {k: "all", t: "Усе"}]; onPicked: k => p.src = k }
            Seg { value: p.flt; items: [{k: "all", t: "Усі"}, {k: "no8d", t: "Без 8D"}, {k: "8d", t: "8D"}]; onPicked: k => p.flt = k }
            Drop { value: p.sort; items: p.sorts; tip: "Порядок"; onPicked: k => p.sort = k }
            Field { icon: "search"; hint: "Пісня чи виконавець"; width: 190; onEdited: t => p.find = t; onAccepted: p.forceActiveFocus() } }
        Rectangle { id: hr; y: bar.y + bar.height + 11; width: parent.width; height: 1; color: Theme.line }
        Txt { anchors { right: parent.right; rightMargin: 18 } y: 12; height: 32; visible: box.width > 860; text: p.view.length === p.items.length ? App.num(p.items.length) : p.view.length + " із " + p.items.length; color: Theme.muted; font.pixelSize: 13 }
        ListView {
            id: list
            x: 8; y: hr.y + 5; width: parent.width - 16; height: parent.height - y - 8; clip: true; boundsBehavior: Flickable.StopAtBounds; model: p.view; bottomMargin: 6
            delegate: Rectangle {
                id: r
                required property var modelData; required property int index
                readonly property bool on: !!p.cur && p.cur.u === modelData.u
                readonly property bool asked: p.ask === modelData.p
                width: list.width - 10; height: 54; radius: 11; color: on ? Theme.a(Theme.accent, .18) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"
                HoverHandler { id: rh }
                TapHandler { enabled: !r.asked; onTapped: { p.play(r.index); p.forceActiveFocus() } }
                Txt { visible: !r.on && !rh.hovered; width: 44; height: parent.height; horizontalAlignment: Text.AlignHCenter; text: r.index + 1; font.pixelSize: 12; color: Theme.muted }
                Icon { visible: !r.on && rh.hovered; x: 14; anchors.verticalCenter: parent.verticalCenter; name: "play"; size: 17 }
                Row { visible: r.on; x: 15; spacing: 2.5; height: parent.height; Repeater { model: 3; Rectangle { required property int index; width: 3; radius: 1.5; color: Theme.link; anchors.verticalCenter: parent.verticalCenter; height: 5
                    SequentialAnimation on height { running: r.on && !!p.dk && p.dk.playing; loops: Animation.Infinite; NumberAnimation { to: 16; duration: 330 + index * 90 } NumberAnimation { to: 5; duration: 360 + index * 70 } } } } }
                Rectangle { x: 44; y: 6; width: 42; height: 42; radius: 8; color: Theme.dark ? "#1a2438" : "#e6ecf6"; Icon { anchors.centerIn: parent; visible: !cv.ready; name: "note"; size: 18; color: Theme.faint } RoundImg { id: cv; anchors.fill: parent; radius: 8; source: r.modelData.c } }
                Column { x: 98; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 98 - rt.width - 14
                    Row { spacing: 7; Txt { text: r.modelData.t; font.weight: 600; width: Math.min(implicitWidth, r.width - 150 - rt.width); color: r.on ? Theme.link : Theme.text } Tag { visible: r.modelData.e8; text: "8D"; ink: Theme.link; anchors.verticalCenter: parent.verticalCenter } }
                    Txt { width: parent.width; text: r.modelData.a; color: Theme.muted; font.pixelSize: 13; visible: !!text } }
                Row { id: rt; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 12
                    Txt { visible: !r.asked && box.width > 640; anchors.verticalCenter: parent.verticalCenter; text: r.modelData.s; font.pixelSize: 12; color: Theme.muted }
                    Txt { visible: !r.asked; anchors.verticalCenter: parent.verticalCenter; width: 38; horizontalAlignment: Text.AlignRight; text: r.modelData.d ? App.dur(r.modelData.d) : ""; font.pixelSize: 13; color: Theme.muted }
                    Txt { visible: r.asked; anchors.verticalCenter: parent.verticalCenter; text: r.asked ? p.sure(r.modelData) : ""; font.pixelSize: 13; font.weight: 500 }
                    Btn { visible: r.asked; text: "Так"; kind: "redfill"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const m = r.modelData; p.ask = ""; if (p.dk) p.dk.drop(m.u); App.call("pl", {op: "trash", p: m.p, src: p.src}, x => { if (x.items) p.take(x) }) } }
                    Btn { visible: r.asked; text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: p.ask = "" }
                    Drop { visible: !r.asked; plain: true; icon: "more"; menuWidth: 240
                        items: [{k: "next", t: "Грати наступною", icon: "next"}, {k: "copy", t: "Скопіювати назву", icon: "copy"}, {k: "reveal", t: "Показати в папці", icon: "files"}].concat(r.modelData.k === "tg" ? [] : [{k: "del", t: "Видалити", icon: "trash", bad: true}])
                        onPicked: k => { const m = r.modelData; if (k === "next") { if (p.cur) { p.dk.playNext(m); App.toast("Заграє після поточної: " + m.t, "") } else p.play(r.index) } else if (k === "copy") { const t = (m.a ? m.a + " — " : "") + m.t; backend.copy(t); App.toast("Скопійовано: " + t, "") } else if (k === "reveal") App.call("pl", {op: "reveal", p: m.p, src: p.src}); else p.ask = m.p } } }
            }
        }
        Bar { view: list; visible: list.visibleArea.heightRatio < .999 }
        Txt { visible: p.loaded && !p.view.length; anchors.centerIn: list; color: Theme.muted; text: p.items.length ? "Нічого не знайдено" : ({queue: "У черзі й у Telegram пісень поки немає", music: "У папці music пісень поки немає", done: "Опублікованих постів із піснями ще немає", all: "Пісень поки немає"})[p.src] }
        Spin { visible: !p.loaded; anchors.centerIn: list }
    }
    Connections { target: p.dk; function onTrackChanged() { const i = p.view.findIndex(x => p.cur && x.u === p.cur.u); if (i >= 0) list.positionViewAtIndex(i, ListView.Contain) } }
}
