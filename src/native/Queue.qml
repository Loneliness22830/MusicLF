import QtQuick

// Черга: ліворуч усі пости за днями, праворуч — вибраний або дії над кількома позначеними. Файли можна перетягнути просто сюди.
Item {
    id: q
    property var s: null
    property string sel: App.pref("q_sel", "")
    property string flt: App.pref("q_flt", "all")
    property string find: ""
    property string ask: ""
    property bool dirty: false
    property var rows: []
    // кілька постів одразу
    property var marks: ({})
    property bool pickMode: false
    property string lastMark
    readonly property var marked: s ? s.items.filter(x => x.kind === "queue" && marks[x.id]) : []
    readonly property bool picking: pickMode || marked.length > 0
    property bool made: false                // чекаємо пост із перетягнутих файлів
    readonly property var post: s ? s.items.find(x => x.id === sel) || null : null
    readonly property var queued: s ? s.items.filter(x => x.kind === "queue") : []
    readonly property var timed: queued.filter(x => x.dt)
    readonly property var wd: ["Неділя", "Понеділок", "Вівторок", "Середа", "Четвер", "П’ятниця", "Субота"]

    function act(op, extra) { App.call("qs", Object.assign({op: op}, extra || {}), r => { if (r.items) take(r) }) }
    function many(what, extra) { act("many", Object.assign({do: what, ids: marked.map(x => x.id)}, extra || {})) }
    function setMarks(ids, on) { const m = Object.assign({}, marks); ids.forEach(i => { if (on) m[i] = true; else delete m[i] }); marks = m }
    function mark(id, range) {
        if (dirty) { App.toast("Спершу збережи підпис (або натисни «Скасувати»)", "warn"); return }
        const P = rows.filter(x => x.p && x.p.kind === "queue").map(x => x.p.id), a = P.indexOf(lastMark || sel), b = P.indexOf(id)
        if (b < 0) return
        if (range && a >= 0) setMarks(P.slice(Math.min(a, b), Math.max(a, b) + 1), true); else setMarks([id], !marks[id])
        lastMark = id; ask = ""; App.stopSounds()
    }
    function markAll() { if (!dirty) { pickMode = true; setMarks(rows.filter(x => x.p && x.p.kind === "queue").map(x => x.p.id), true) } }
    function unmark() { marks = ({}); pickMode = false; lastMark = ""; ask = "" }
    function take(r) {
        const busy = s && s.job, first = !s
        s = r
        const want = App.pref("q_name", ""); if (want) { const p = s.items.find(x => x.name === want); App.setPref("q_name", ""); if (p) sel = p.id }
        if (!s.items.find(x => x.id === sel)) { sel = (s.items[0] || {}).id || ""; dirty = false }
        fill()
        if (first) { const i = rows.findIndex(r => r.p && r.p.id === sel); if (i > 0) list.positionViewAtIndex(i, ListView.Center) }
        if ((busy || made) && !s.job && s.msg) { App.toast(s.msg.text, s.msg.kind); App.call("qs", {op: "seen"}); if (made && s.msg.id) { unmark(); flt = "all"; sel = s.msg.id; App.setPref("q_sel", sel); show.restart() } made = false }
        if (Object.keys(marks).some(i => !s.items.find(x => x.id === i))) { const m = {}; s.items.forEach(x => { if (marks[x.id]) m[x.id] = true }); marks = m; if (!Object.keys(m).length) unmark() }
        if (s.job) poll.interval = 700; else if (s.items.some(x => x.vpath && !x.probe)) poll.interval = 1600; else poll.interval = 30000
        if(App.visualActive)poll.restart()
    }
    function dayLabel(k) {
        if (k === "none") return "Без часу — за чергою"
        const d = new Date(k + "T00:00"), t = new Date(); t.setHours(0, 0, 0, 0)
        const n = Math.round((d - t) / 864e5)
        return (n === 0 ? "Сьогодні" : n === 1 ? "Завтра" : n === -1 ? "Вчора" : wd[d.getDay()]) + " · " + App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1)
    }
    function title(p) {
        const f = p.songs.filter(x => !x.e8)[0] || p.songs[0]
        return f ? (f.a ? f.a + " — " : "") + f.t + (p.songs.length > 1 ? " +" + (p.songs.length - 1) : "") : p.vpath ? "Лише відео" : "Порожній пост"
    }
    function fill() {
        const f = find.toLowerCase(), out = []; let prev = null
        s.items.filter(p => (flt === "all" || (flt === "queue" && p.kind === "queue") || (flt === "tg" && p.kind === "tg") || (flt === "err" && (p.err || p.late)))
                && (!f || (p.name + " " + p.songs.map(x => x.t + " " + x.a).join(" ") + " " + p.caption).toLowerCase().includes(f)))
            .sort((a, b) => (a.dt === null) - (b.dt === null) || String(a.dt).localeCompare(String(b.dt)) || a.name.localeCompare(b.name))
            .forEach(p => { const k = p.dt ? p.dt.slice(0, 10) : "none"; if (k !== prev) { out.push({day: dayLabel(k)}); prev = k } out.push({p: p}) })
        const y = list.contentY; rows = out; list.contentY = Math.max(0, Math.min(y, list.contentHeight - list.height))
    }
    function choose(id) {
        if (id === sel) return
        if (dirty) { App.toast("Спершу збережи підпис (або натисни «Скасувати»)", "warn"); return }
        sel = id; ask = ""; App.setPref("q_sel", id); App.stopSounds()
    }
    function move(k) {
        const P = rows.filter(r => r.p), i = P.findIndex(r => r.p.id === sel), n = P[Math.max(0, Math.min(P.length - 1, i + k))]
        if (n) { choose(n.p.id); list.positionViewAtIndex(rows.indexOf(n), ListView.Contain) }
    }
    onFltChanged: { App.setPref("q_flt", flt); if (s) fill() }
    onFindChanged: searchLater.restart()
    Timer { id:searchLater; interval:100; onTriggered:if(q.s)q.fill() }
    Component.onCompleted: { App.open("qs", null, r => { if (r.items) take(r) }, r => !App.pref("q_name", "") && (!sel || r.items.some(x => x.id === sel))); forceActiveFocus() }
    function pollNow(){
        if(!App.visualActive)return
        if(dirty){poll.restart();return}
        if(!s || !s.job){act("state");return}
        App.call("qs",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
            else act("state")
        })
    }
    Timer { id:poll; interval:30000; onTriggered:q.pollNow() }
    Timer { id: show; interval: 60; onTriggered: { const i = q.rows.findIndex(r => r.p && r.p.id === q.sel); if (i >= 0) list.positionViewAtIndex(i, ListView.Center) } }
    Connections { target: App; function onRefresh() { if (App.visualActive && q.s && !q.dirty) q.act("state") } function onVisualActiveChanged(){if(App.visualActive && q.s)q.pollNow();else if(!App.visualActive)poll.stop()} }
    focus: true
    Keys.onDownPressed: move(1)
    Keys.onUpPressed: move(-1)
    Keys.onDeletePressed: if (picking ? marked.length > 0 : q.post && q.post.kind === "queue") ask = "del"
    Keys.onEscapePressed: e => { if (plan) plan = null; else if (ask) ask = ""; else if (picking) unmark(); else e.accepted = false }
    Keys.onSpacePressed: if (sel) mark(sel, false)
    Keys.onReturnPressed: e => { if (plan) make(); else e.accepted = false }
    Keys.onPressed: e => { if (e.key === Qt.Key_A && e.modifiers & Qt.ControlModifier) { markAll(); e.accepted = true } }

    // ---- файли, перетягнуті на сторінку ----
    property var plan: null                  // що з них вийде: {posts, slot, …}
    property bool auto: true
    property bool eight: false
    function make() { const p = plan; plan = null; made = true; act("make", {paths: p.paths, n: p.posts.length, auto: auto && !!p.slot, add8: eight && p.one}) }
    DropArea {
        id: drop
        anchors.fill: parent
        onEntered: e => { if (!e.hasUrls || !q.s || q.s.job || q.plan) e.accepted = false }
        onDropped: e => {
            if (!q.s || q.s.job) return
            if (q.dirty) { App.toast("Спершу збережи підпис (або натисни «Скасувати»)", "warn"); return }
            e.accept(Qt.CopyAction)
            App.call("qs", {op: "drop", urls: e.urls.map(String)}, r => { if (r.ok) { q.plan = r; q.auto = true; q.eight = r.eight; q.forceActiveFocus() } })
        }
    }

    Head {
        id: head
        x: 34; y: 26; width: parent.width - 68
        title: "Черга"; sub: "Усі пости: і в черзі програми, і відкладені в Telegram"
    }

    Item {
        id: win
        x: 34; y: 108; width: parent.width - 68; height: parent.height - y - 26
        Card { anchors.fill: parent; radius: Theme.r(16); }

        // ---- верх: лічильники, фільтр, пошук ----
        Item {
            id: top
            width: parent.width; height: 54
            Row {
                x: 18; height: parent.height; spacing: 18
                Repeater {
                    model: !q.s ? [] : [[q.queued.length, "у черзі", Theme.text], [q.timed.length, "з часом", Theme.text], [q.queued.length - q.timed.length, "без часу", Theme.warnInk],
                        [q.queued.filter(x => x.err).length, "з помилкою", Theme.badInk], [q.queued.filter(x => x.late).length, "прострочено", Theme.badInk], [q.s.items.length - q.queued.length, "у Telegram", Theme.tg]].filter((x, i) => x[0] || i < 1 || i === 5)
                    Row { required property var modelData; spacing: 6; anchors.verticalCenter: parent.verticalCenter; opacity: x + width + 28 < tools.x ? 1 : 0      // не вміщається — не показуємо
                        Txt { id: a; text: modelData[0]; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(22, 16); color: modelData[2] } Txt { anchors.baseline: a.baseline; text: modelData[1]; font.pixelSize: 13; color: Theme.muted } }
                }
            }
            Row {
                id: tools
                anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 10
                Btn { id: all; property bool sure: false; visible: !!q.s && q.s.tg_ok && q.timed.length > 0 && win.width > 1080; icon: "send"; kind: sure ? "acc" : "solid"; text: sure ? "Передати " + q.timed.length + "? Натисни ще раз" : "Усі в Telegram"
                      tip: "Усі пости з часом — відкладеними в Telegram: вийдуть, навіть коли ПК вимкнений"; onClicked: { if (sure) { sure = false; q.act("pushall") } else { sure = true; calm.restart() } } Timer { id: calm; interval: 4500; onTriggered: all.sure = false } }
                Seg { value: q.flt; items: [{k: "all", t: "Усі"}, {k: "queue", t: "Черга"}, {k: "tg", t: "Telegram"}, {k: "err", t: "Проблеми"}]; onPicked: k => q.flt = k }
                Field { icon: "search"; hint: "Пісня, №, підпис"; width: 200; onEdited: t => q.find = t; onAccepted: q.forceActiveFocus() }
            }
            Rectangle { y: parent.height; width: parent.width; height: 1; color: Theme.line }
        }

        // ---- список ----
        Item {
            id: lh
            visible: q.queued.length > 1 || q.picking; x: 8; y: 55; width: list.width; height: visible ? 42 : 0
            Btn { visible: !q.picking; x: 2; anchors.verticalCenter: parent.verticalCenter; kind: "ghost"; icon: "done"; text: "Вибрати кілька"; implicitHeight: 30; tip: "Або клацай по постах із Ctrl (по одному) чи Shift (підряд)"; onClicked: if (!q.dirty) q.pickMode = true; else App.toast("Спершу збережи підпис (або натисни «Скасувати»)", "warn") }
            Row { visible: q.picking; x: 2; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                Btn { kind: "ghost"; text: "Усі"; implicitHeight: 30; tip: "Ctrl+A"; onClicked: q.markAll() } Btn { visible: q.marked.length > 0; kind: "ghost"; text: "Жодного"; implicitHeight: 30; onClicked: q.marks = ({}) } }
            Btn { visible: q.picking; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } text: "Готово"; implicitHeight: 30; tip: "Esc"; onClicked: q.unmark() }
        }
        ListView {
            id: list
            x: 8; y: 55 + lh.height; width: Math.max(340, Math.min(480, parent.width * .37)) - 8; height: parent.height - y - 8
            clip: true; model: q.rows; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 200; topMargin: 2; bottomMargin: 8
            delegate: Item {
                id: row
                required property var modelData
                readonly property var p: modelData.p || null
                readonly property bool can: !!p && p.kind === "queue"
                readonly property bool marked: !!p && !!q.marks[p.id]
                readonly property bool on: q.picking ? marked : !!p && p.id === q.sel
                width: list.width; height: p ? 68 : 38
                Row { visible: !row.p; x: 10; height: 38; spacing: 10
                    Txt { height: parent.height; topPadding: 8; text: (row.modelData.day || "").toUpperCase(); font.pixelSize: 12; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: text.startsWith("СЬОГОДНІ") ? Theme.link : Theme.muted }
                    Rectangle { y: 22; height: 1; width: Math.max(0, row.width - x - 22); color: Theme.line } }
                Rectangle {
                    visible: !!row.p; x: 2; width: parent.width - 14; height: 66; radius: Theme.r(11); opacity: q.picking && !row.can ? .4 : 1
                    color: row.on ? Theme.mix(Theme.card, Theme.accent, Theme.selK) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"
                    Rectangle { visible: row.on; width: 3; height: 42; radius: Theme.r(2); anchors.verticalCenter: parent.verticalCenter; color: Theme.meter }
                    Rectangle { x: 10; y: 7; width: 52; height: 52; radius: Theme.r(9); color: Theme.box
                        Icon { anchors.centerIn: parent; visible: !th.ready; name: row.p && !row.p.songs.length ? "film" : "note"; size: 22; color: Theme.faint }
                        RoundImg { id: th; songTitle: row.p && row.p.songs.length && row.p.songs[0].t || ""; anchors.fill: parent; radius: Theme.r(9); source: !row.p ? "" : row.p.probe && row.p.probe.th || (row.p.songs[0] || {}).c || "" }
                        Rectangle { visible: row.can && !q.picking && rm.containsMouse; x: -5; y: -4; width: 22; height: 22; radius: Theme.r(11); color: rm.corner ? Theme.accent : Theme.card; border.width: 1.5; border.color: rm.corner ? Theme.accent : Theme.muted; Icon { anchors.centerIn: parent; name: "check"; size: 12; weight: 2.6; color: rm.corner ? Theme.on : Theme.muted } }
                        Rectangle { visible: row.can && q.picking; anchors.fill: parent; radius: Theme.r(9); color: Qt.rgba(6/255, 10/255, 20/255, row.marked ? .3 : .5)
                            Rectangle { anchors.centerIn: parent; width: 26; height: 26; radius: Theme.r(13); color: row.marked ? Theme.accent : Qt.rgba(0, 0, 0, .35); border.width: 2; border.color: row.marked ? Theme.accent : "#ffffff"; Icon { visible: row.marked; anchors.centerIn: parent; name: "check"; size: 15; weight: 2.6; color: Theme.on } } } }
                    Column { x: 74; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 74 - rt.width - 20; spacing: 2
                        Txt { width: parent.width; text: !row.p ? "" : (row.p.kind === "tg" ? "" : "№" + row.p.name + " · ") + q.title(row.p); font.weight: 600; font.pixelSize: 14 }
                        Txt { width: parent.width; text: row.p ? (row.p.caption || "").split("\n")[0] || "без підпису" : ""; font.pixelSize: 13; color: Theme.muted } }
                    Column { id: rt; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 4
                        Txt { anchors.right: parent.right; text: row.p && row.p.dt ? row.p.dt.slice(11, 16) : "—"; font.pixelSize: 13; font.weight: 600; color: row.p && row.p.late ? Theme.bad : row.p && row.p.dt ? Theme.link : Theme.muted }
                        Row { anchors.right: parent.right; spacing: 4
                            Tag { visible: !!row.p && row.p.kind === "tg"; text: "Telegram"; ink: Theme.tg } Tag { visible: !!row.p && !!row.p.err; text: "помилка"; ink: Theme.bad } Tag { visible: !!row.p && row.p.target === "test"; text: "тест"; ink: Theme.warn } Tag { visible: !!row.p && !!row.p.probe && !!row.p.probe.sil; text: "без звуку"; ink: Theme.muted } } }
                    HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor }
                    MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true
                        readonly property bool corner: mouseX < 32 && mouseY < 30      // кружечок у кутку обкладинки
                        onClicked: e => { q.forceActiveFocus(); if (row.can && (q.picking || corner || e.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))) q.mark(row.p.id, !!(e.modifiers & Qt.ShiftModifier)); else if (!q.picking) q.choose(row.p.id) } }
                }
            }
        }
        Bar { view: list }
        Txt { visible: !!q.s && q.s.items.length > 0 && !q.rows.length; x: 8; width: list.width; y: 150; horizontalAlignment: Text.AlignHCenter; text: "Нічого не знайдено"; color: Theme.muted }
        Rectangle { visible: !!q.s && q.s.items.length > 0; x: list.x + list.width + 4; y: 55; width: 1; height: parent.height - 56; color: Theme.line }

        PulseWave {
            anchors.horizontalCenter: parent.horizontalCenter
            y: emptyHint.y + 20 - height/2; width: parent.width - 36
            height: Math.min(158, width*.23, parent.height*.4)
            visible: emptyHint.visible; hollow: true; opacity: .87
        }
        Column { id: emptyHint; visible: !!q.s && !q.s.items.length; anchors.centerIn: parent; spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "queue"; size: 42; color: Theme.ico; weight: 1.2 }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Черга порожня"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Перетягни сюди відео й пісні або склади пости у «Пакетно»"; color: Theme.muted } }

        // ---- вибраний пост ----
        Flickable {
            id: det
            x: list.x + list.width + 5; y: 55; width: parent.width - x; height: parent.height - y - 1; clip: true; contentHeight: body.height + 40; boundsBehavior: Flickable.StopAtBounds
            visible: !!q.post && !q.picking
            Item {
                id: body
                x: 22; y: 18; width: det.width - 44; height: Math.max(vbox.visible ? vbox.y + vbox.height : 0, side.y + side.height)
                readonly property var p: q.post || {songs: [], caption: "", dt: "", name: "", kind: "queue"}
                readonly property bool tg: p.kind === "tg"
                Txt { height: 34; text: body.tg ? "Відкладений пост" : "Пост №" + body.p.name; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; id: ttl }
                Tag { x: ttl.implicitWidth + 12; y: 8; text: body.tg ? "у Telegram" : body.p.tname || ""; most: acts.x - x - 10; visible: !!text && most > 60; ink: body.tg ? Theme.tg : body.p.target === "test" ? Theme.warn : Theme.muted }
                Row {
                    id: acts
                    anchors.right: parent.right; spacing: 7; visible: q.ask === ""
                    Btn { visible: !body.tg; text: "Зараз"; icon: "play"; kind: "acc"; tip: "Опублікувати просто зараз (з підтвердженням)"; onClicked: q.ask = "now" }
                    Btn { visible: !body.tg && !!q.s && q.s.tg_ok && !!body.p.dt; text: "У Telegram"; icon: "send"; tip: "Відкласти в Telegram на цей час — вийде, навіть коли ПК вимкнений"; onClicked: q.act("push", {id: q.sel}) }
                    Btn { visible: !body.tg; icon: "up"; tip: "Вище в черзі"; onClicked: q.act("move", {id: q.sel, dir: "up"}) }
                    Btn { visible: !body.tg; icon: "down"; tip: "Нижче в черзі"; onClicked: q.act("move", {id: q.sel, dir: "down"}) }
                    Btn { icon: "files"; tip: "Відкрити папку поста"; onClicked: q.act("reveal", {id: q.sel}) }
                    Btn { visible: !body.tg; icon: "trash"; kind: "red"; tip: "У кошик (тиждень можна відновити)"; onClicked: q.ask = "del" }
                }
                Rectangle {
                    visible: q.ask !== ""; anchors.right: parent.right; height: 36; width: ar.width + 20; radius: Theme.r(10); color: Theme.a(q.ask === "del" ? Theme.bad : Theme.accent, .16)
                    Row { id: ar; x: 14; height: parent.height; spacing: 8
                        Txt { height: parent.height; text: q.ask === "del" ? "Прибрати пост у кошик?" : "Опублікувати зараз" + (body.p.tname ? " у " + body.p.tname : "") + "?"; font.weight: 500; font.pixelSize: 13 }
                        Btn { text: "Так"; kind: q.ask === "del" ? "redfill" : "acc"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const w = q.ask; q.ask = ""; App.freeFiles(); q.forceActiveFocus(); q.act(w === "del" ? "trash" : "now", {id: q.sel}) } }
                        Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: q.ask = "" } }
                }
                Rectangle { id: errb; visible: !!body.p.err; y: 48; width: parent.width; height: visible ? et.height + 22 : 0; radius: Theme.r(12); color: Theme.a(Theme.bad, .13)
                    Icon { x: 13; y: 11; name: "alert"; size: 18; color: Theme.bad } Txt { id: et; x: 42; y: 11; width: parent.width - 56; text: body.p.err || ""; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 } }

                Rectangle {
                    id: vbox
                    readonly property bool wide: poster.ready && poster.wide
                    readonly property bool below: body.width < 640
                    visible: !!body.p.vpath; y: 52 + (errb.visible ? errb.height + 10 : 0); radius: Theme.r(13); color: "#000"
                    width: below ? body.width : wide ? Math.min(460, body.width * .52) : Math.min(290, body.width * .38); height: below ? 300 : wide ? width * 9 / 16 : Math.min(500, width * 16 / 9)
                    RoundImg { id: poster; anchors.fill: parent; radius: Theme.r(13); visible: !vid.active; source: body.p.probe && body.p.probe.th || "" }
                    Rectangle { visible: !vid.active; anchors.centerIn: parent; width: 58; height: 58; radius: Theme.r(29); color: vh.hovered ? Theme.accent : Qt.rgba(0, 0, 0, .6); Icon { anchors.centerIn: parent; name: "play"; size: 28; color: "#fff" }
                        HoverHandler { id: vh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: { vid.setSource("Video.qml", {url: backend.file(body.p.vpath)}); vid.active = true } } }
                    Loader { id: vid; anchors.fill: parent; active: false; readonly property string own: body.p.vpath || ""; onOwnChanged: { active = false; source = "" } }
                    Connections { target: App; function onCloseVideos() { vid.active = false; vid.source = "" } }
                }

                Column {
                    id: side
                    x: vbox.visible && !vbox.below ? vbox.width + 16 : 0; y: vbox.visible && vbox.below ? vbox.y + vbox.height + 14 : 52 + (errb.visible ? errb.height + 10 : 0); width: body.width - x; spacing: 12
                    Box {
                        icon: "note"; title: "Пісні · " + body.p.songs.length
                        Repeater { model: body.p.songs
                            Item { required property var modelData; readonly property bool on: App.songOn && App.song === modelData.u; width: parent.width; height: 50
                                Rectangle { y: 4; width: 42; height: 42; radius: Theme.r(8); color: Theme.box; Icon { anchors.centerIn: parent; visible: !cv.ready; name: "note"; size: 19; color: Theme.faint } RoundImg { id: cv; songTitle: modelData.t || ""; anchors.fill: parent; radius: Theme.r(8); source: modelData.c || "" } }
                                Column { x: 54; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54 - 96; Row { spacing: 7; Txt { text: modelData.t; font.weight: 600; width: Math.min(implicitWidth, side.width - 210) } Tag { visible: modelData.e8; text: "8D"; ink: Theme.link; anchors.verticalCenter: parent.verticalCenter } } Txt { width: parent.width; text: modelData.a || ""; color: Theme.muted; font.pixelSize: 13 } }
                                Txt { anchors { right: parent.right; rightMargin: 46 } height: parent.height; text: modelData.d ? App.dur(modelData.d) : ""; color: Theme.muted; font.pixelSize: 13 }
                                Rectangle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 34; height: 34; radius: Theme.r(17); color: on || ph.hovered ? Theme.accent : Theme.fill; Icon { anchors.centerIn: parent; name: on ? "pause" : "play"; size: 17; color: on || ph.hovered ? Theme.on : Theme.text } HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.playSong(modelData.u) } } } }
                        Txt { visible: !body.p.songs.length; text: "Пісень немає"; color: Theme.muted; font.pixelSize: 13 }
                    }
                    Box {
                        icon: "pen"; title: "Підпис"
                        Rectangle { visible: !body.tg; width: parent.width; height: Math.max(92, Math.min(230, cap.contentHeight + 22)); radius: Theme.r(10); color: Theme.field; border.width: cap.activeFocus ? 1.5 : 1; border.color: cap.activeFocus ? Theme.accent : Theme.line
                            Flickable { id: cf; anchors { fill: parent; margins: 11 } contentHeight: cap.contentHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                                TextEdit { id: cap; width: cf.width; height: Math.max(cf.height, contentHeight); color: Theme.text; font.family: Theme.font; font.pixelSize: 14; wrapMode: TextEdit.Wrap; selectByMouse: true; selectionColor: Theme.accent; selectedTextColor: Theme.on
                                    readonly property string saved: body.p.id + "\u0000" + body.p.caption
                                    onSavedChanged: if (!q.dirty) text = body.p.caption || ""
                                    Component.onCompleted: text = body.p.caption || ""
                                    onTextChanged: if (activeFocus) q.dirty = text !== (body.p.caption || "")
                                    onCursorRectangleChanged: { if (cursorRectangle.y < cf.contentY) cf.contentY = cursorRectangle.y; else if (cursorRectangle.y + cursorRectangle.height > cf.contentY + cf.height) cf.contentY = cursorRectangle.y + cursorRectangle.height - cf.height }
                                    Keys.onPressed: e => { if (e.key === Qt.Key_S && e.modifiers & Qt.ControlModifier) { saveCap(); e.accepted = true } }
                                    function saveCap() { q.dirty = false; q.act("caption", {id: q.sel, text: text}) } } }
                            Txt { visible: !cap.text && !cap.activeFocus; x: 12; y: 11; text: "Підпис до відео"; color: Theme.muted } }
                        Row { visible: !body.tg; spacing: 9; topPadding: 4
                            Btn { text: "Зберегти"; kind: "acc"; enabled: q.dirty; tip: "Ctrl+S"; onClicked: cap.saveCap() }
                            Btn { visible: q.dirty; text: "Скасувати"; kind: "ghost"; onClicked: { q.dirty = false; cap.text = body.p.caption || "" } }
                            Btn { visible: !q.dirty && !!body.p.own_caption; text: "Стандартний"; kind: "ghost"; tip: "Повернути підпис із налаштувань"; onClicked: q.act("caption", {id: q.sel, text: ""}) }
                            Txt { visible: !q.dirty && !body.p.own_caption; height: 32; text: "зараз — стандартний із налаштувань"; color: Theme.muted; font.pixelSize: 13 } }
                        Txt { visible: body.tg; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.3; text: body.p.caption || "без підпису"; color: body.p.caption ? Theme.text : Theme.muted }
                    }
                    Box {
                        icon: "calendar"; title: "Коли"; z: 5
                        Flow { width: parent.width; visible: !body.tg; spacing: 9
                            DatePick { value: body.p.dt || ""; onPicked: v => q.act("time", {id: q.sel, dt: v}) }
                            Btn { visible: !!body.p.dt; text: "Без часу"; kind: "ghost"; implicitHeight: 34; tip: "Вийде за чергою"; onClicked: q.act("time", {id: q.sel, dt: null}) }
                            Txt { visible: !body.p.dt; height: 34; text: "вийде за чергою"; color: Theme.muted; font.pixelSize: 13 }
                            Tag { visible: !!body.p.late; text: "час минув"; ink: Theme.bad; y: 7 } }
                        Txt { visible: body.tg; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.text2; font.pixelSize: 13
                              text: body.p.dt ? "Вийде " + body.p.dt.slice(8, 10) + "." + body.p.dt.slice(5, 7) + " о " + body.p.dt.slice(11, 16) + " — сам, навіть коли ПК вимкнений. Змінити час чи скасувати можна в самому Telegram." : "" }
                    }
                }
            }
        }
        Bar { view: det; visible: det.visible && det.visibleArea.heightRatio < .999 }

        // ---- кілька позначених ----
        Flickable {
            id: bulk
            readonly property int n: q.marked.length
            readonly property int timed: q.marked.filter(x => x.dt).length
            x: det.x; y: 55; width: det.width; height: det.height; clip: true; contentHeight: bc.height + 44; boundsBehavior: Flickable.StopAtBounds; visible: q.picking
            Column { visible: !bulk.n; anchors.horizontalCenter: parent.horizontalCenter; y: bulk.height * .36; spacing: 8
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "done"; size: 40; color: Theme.ico; weight: 1.2 }
                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Познач пости ліворуч"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Shift і клік позначає всі підряд"; color: Theme.muted } }
            Column {
                id: bc
                visible: bulk.n > 0; x: 22; y: 18; width: bulk.width - 44; spacing: 12
                Txt { height: 26; text: "Вибрано: " + bulk.n + " " + App.plural(bulk.n, "пост", "пости", "постів"); font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                Txt { visible: !!text; text: bulk.timed === bulk.n ? "Усі з часом" : bulk.timed ? "З часом: " + bulk.timed + ", без часу: " + (bulk.n - bulk.timed) : "Усі без часу"; font.pixelSize: 13; color: Theme.muted; bottomPadding: 4 }
                Box { icon: "clock"; title: "Зсунути час"; visible: bulk.timed > 0
                    Flow { width: parent.width; spacing: 8
                        Repeater { model: [["− 1 день", -1440], ["− 1 год", -60], ["− 30 хв", -30], ["+ 30 хв", 30], ["+ 1 год", 60], ["+ 1 день", 1440], ["+ 1 тиждень", 10080]]; Btn { required property var modelData; text: modelData[0]; onClicked: q.many("shift", {min: modelData[1]}) } } } }
                Box { icon: "calendar"; title: "Поставити час"
                    Flow { width: parent.width; spacing: 8
                        Btn { text: "Найближчі вільні години"; kind: "acc"; onClicked: q.many("spread") } Btn { text: "Після останнього поста"; tip: "Далі за всі пости, які вже мають час"; onClicked: q.many("spread", {after: true}) } Btn { visible: bulk.timed > 0; text: "Прибрати час"; tip: "Вийдуть за чергою"; onClicked: q.many("clear") } }
                    Txt { width: parent.width; text: App.info.times.length ? "Години з твого розкладу: " + App.info.times.join(", ") : "У розкладі немає годин: додай їх у Налаштуваннях"; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone } }
                Row { spacing: 8; visible: q.ask === ""
                    Btn { visible: !!q.s && q.s.tg_ok && bulk.timed > 0; icon: "send"; text: "У Telegram: " + bulk.timed; tip: "Відкладеними в Telegram: вийдуть, навіть коли ПК вимкнений"; onClicked: q.ask = "push" }
                    Btn { icon: "trash"; kind: "red"; text: "У кошик"; tip: "Delete"; onClicked: q.ask = "del" } }
                Rectangle { visible: q.ask !== ""; height: 40; width: br.width + 22; radius: Theme.r(10); color: Theme.a(q.ask === "del" ? Theme.bad : Theme.accent, .16)
                    Row { id: br; x: 14; height: parent.height; spacing: 8
                        Txt { height: parent.height; text: q.ask === "del" ? "Прибрати в кошик: " + bulk.n + "?" : "Передати в Telegram: " + bulk.timed + "?"; font.weight: 500; font.pixelSize: 13 }
                        Btn { text: "Так"; kind: q.ask === "del" ? "redfill" : "acc"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const w = q.ask; q.ask = ""; App.freeFiles(); q.forceActiveFocus(); q.many(w === "del" ? "trash" : "push") } }
                        Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: q.ask = "" } } }
                Box { icon: "queue"; title: "Вибрані пости"
                    Repeater { model: q.marked.slice().sort((a, b) => (a.dt === null) - (b.dt === null) || String(a.dt).localeCompare(String(b.dt)) || a.name.localeCompare(b.name))
                        Item { required property var modelData; width: parent.width; height: 32
                            Txt { height: parent.height; width: parent.width - 170; text: "№" + modelData.name + " · " + q.title(modelData); font.pixelSize: 13 }
                            Txt { anchors { right: parent.right; rightMargin: 38 } height: parent.height; text: modelData.dt ? modelData.dt.slice(8, 10) + "." + modelData.dt.slice(5, 7) + " о " + modelData.dt.slice(11, 16) : "без часу"; font.pixelSize: 13; color: modelData.dt ? Theme.link : Theme.muted }
                            Btn { anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 28; implicitHeight: 28; kind: "ghost"; icon: "close"; tip: "Не вибирати"; onClicked: q.setMarks([modelData.id], false) } } } }
            }
        }
        Bar { view: bulk; visible: bulk.visible && bulk.visibleArea.heightRatio < .999 }

        // ---- щось робиться ----
        Rectangle {
            visible: !!q.s && !!q.s.job; anchors.fill: parent; radius: Theme.r(16); color: Theme.a(Theme.bg, .72); z: 20
            MouseArea { anchors.fill: parent; hoverEnabled: true }
            Item { anchors.centerIn: parent; width: 430; height: 96
                Card { anchors.fill: parent; from: Theme.pop; edge: Theme.line2 }
                Spin { x: 24; anchors.verticalCenter: parent.verticalCenter }
                Column { x: 70; anchors.verticalCenter: parent.verticalCenter; width: 340; spacing: 4; Txt { width: parent.width; text: q.s && q.s.job ? q.s.job.label : ""; font.pixelSize: 16; font.weight: 600 } Txt { width: parent.width; text: q.s && q.s.job ? q.s.job.step || "" : ""; color: Theme.muted; font.pixelSize: 13 } } }
        }
        Spin { anchors.centerIn: parent; visible: !q.s }

        // ---- файли над вікном ----
        Rectangle {
            visible: opacity > 0; opacity: drop.containsDrag ? 1 : 0; anchors.fill: parent; radius: Theme.r(16); color: Theme.a(Theme.mix(Theme.bg, Theme.accent, .16), .95); border.width: 2; border.color: Theme.accent; z: 25
            Behavior on opacity { NumberAnimation { duration: Theme.motion ? 120 : 0 } }
            Column { anchors.centerIn: parent; spacing: 9
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "plus"; size: 46; color: Theme.link; weight: 1.6 }
                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Відпусти, щоб зробити пост"; font.pixelSize: Theme.px(27, 23); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Відео mp4 і до двох пісень mp3. Кілька відео стануть кількома постами"; color: Theme.text2 } } }
    }

    // ---- що вийде з перетягнутих файлів ----
    Rectangle {
        id: dlg
        readonly property var p: q.plan || {posts: [], slot: "", own: 0, other: 0}
        readonly property bool single: p.posts.length === 1
        visible: !!q.plan; anchors.fill: parent; color: Qt.rgba(0, 0, 0, .5); z: 30
        MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true; onClicked: q.forceActiveFocus() }
        Item { anchors.centerIn: parent; width: Math.min(600, parent.width - 60); height: dc.height + 50
            Card { anchors.fill: parent; radius: Theme.r(18); from: Theme.pop }
            Column { id: dc; x: 26; y: 24; width: parent.width - 52; spacing: 15
                Txt { text: dlg.single ? "Новий пост" : "Нових постів: " + dlg.p.posts.length; font.pixelSize: Theme.px(24, 21); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                ListView { id: dl; width: parent.width; height: Math.min(contentHeight, 270); clip: true; spacing: 7; boundsBehavior: Flickable.StopAtBounds; model: dlg.p.posts
                    delegate: Rectangle { id: dr; required property var modelData; required property int index; width: dl.width; height: fc.height + 22; radius: Theme.r(11); color: Theme.field
                        Column { id: fc; x: 14; y: 11; width: parent.width - 28; spacing: 6
                            Repeater { model: (dr.modelData.v ? [["film", dr.modelData.v]] : []).concat(dr.modelData.s.map(x => ["note", x]))
                                Row { required property var modelData; spacing: 10; Icon { anchors.verticalCenter: parent.verticalCenter; name: modelData[0]; size: 16; color: Theme.link } Txt { width: fc.width - 26; text: modelData[1]; font.pixelSize: 13; font.weight: modelData[0] === "film" ? 600 : 500 } } } } } }
                Column { width: parent.width; spacing: 9
                    Txt { text: "Коли"; font.pixelSize: 13; font.weight: 600; color: Theme.text2 }
                    Flow { width: parent.width; spacing: 8
                        Pick { visible: !!dlg.p.slot; icon: "clock"; on: q.auto; text: dlg.single ? dlg.p.slot.charAt(0).toUpperCase() + dlg.p.slot.slice(1) : "По вільних годинах, перший " + dlg.p.slot; onClicked: q.auto = true }
                        Pick { on: !q.auto || !dlg.p.slot; text: "Без часу"; onClicked: q.auto = false } } }
                Sw { visible: !!dlg.p.one && !!dlg.p.ffmpeg; on: q.eight; text: "Додати 8D-версію пісні"; onToggled: z => q.eight = z }
                Txt { width: parent.width; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25
                      text: (dlg.p.own ? "Файли з папок програми переїдуть у пост, решта копіюється." : "Файли копіюються, оригінали лишаються на місці.") + (dlg.p.other ? " Інших файлів пропущено: " + dlg.p.other + "." : "") + " Підпис і час можна змінити потім." }
                Row { spacing: 9; Btn { kind: "acc"; implicitHeight: 38; pad: 20; text: "Створити"; onClicked: q.make() } Btn { implicitHeight: 38; pad: 18; text: "Скасувати"; onClicked: q.plan = null } } } }
    }
}
