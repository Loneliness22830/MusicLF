import QtQuick

// Черга: ліворуч усі пости за днями, праворуч — вибраний
Item {
    id: q
    property var s: null
    property string sel: App.pref("q_sel", "")
    property string flt: App.pref("q_flt", "all")
    property string find: ""
    property string ask: ""
    property bool dirty: false
    property var rows: []
    readonly property var post: s ? s.items.find(x => x.id === sel) || null : null
    readonly property var queued: s ? s.items.filter(x => x.kind === "queue") : []
    readonly property var timed: queued.filter(x => x.dt)
    readonly property var wd: ["Неділя", "Понеділок", "Вівторок", "Середа", "Четвер", "П’ятниця", "Субота"]

    function act(op, extra) { App.call("qs", Object.assign({op: op}, extra || {}), r => { if (r.items) take(r) }) }
    function take(r) {
        const busy = s && s.job, first = !s
        s = r
        const want = App.pref("q_name", ""); if (want) { const p = s.items.find(x => x.name === want); App.setPref("q_name", ""); if (p) sel = p.id }
        if (!s.items.find(x => x.id === sel)) { sel = (s.items[0] || {}).id || ""; dirty = false }
        fill()
        if (first) { const i = rows.findIndex(r => r.p && r.p.id === sel); if (i > 0) list.positionViewAtIndex(i, ListView.Center) }
        if (busy && !s.job && s.msg) { App.toast(s.msg.text, s.msg.kind); App.call("qs", {op: "seen"}) }
        if (s.job) poll.interval = 700; else if (s.items.some(x => x.vpath && !x.probe)) poll.interval = 1600; else poll.interval = 30000
        poll.restart()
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
    onFindChanged: if (s) fill()
    Component.onCompleted: { act("state"); forceActiveFocus() }
    Timer { id: poll; interval: 30000; onTriggered: if (q.dirty) restart(); else act("state") }
    focus: true
    Keys.onDownPressed: move(1)
    Keys.onUpPressed: move(-1)

    Head {
        id: head
        x: 34; y: 26; width: parent.width - 68
        title: "Черга"; sub: "Усі пости: і в черзі програми, і відкладені в Telegram"
    }

    Item {
        id: win
        x: 34; y: 108; width: parent.width - 68; height: parent.height - y - 26
        Card { anchors.fill: parent; radius: 16; from: Theme.dark ? "#142036" : "#ffffff"; to: Theme.dark ? "#0c1322" : "#f6f9fe" }

        // ---- верх: лічильники, фільтр, пошук ----
        Item {
            id: top
            width: parent.width; height: 54
            Row {
                x: 18; height: parent.height; spacing: 18
                Repeater {
                    model: !q.s ? [] : [[q.queued.length, "у черзі", Theme.text], [q.timed.length, "з часом", Theme.text], [q.queued.length - q.timed.length, "без часу", Theme.warn],
                        [q.queued.filter(x => x.err).length, "з помилкою", Theme.bad], [q.queued.filter(x => x.late).length, "прострочено", Theme.bad], [q.s.items.length - q.queued.length, "у Telegram", Theme.tg]].filter((x, i) => x[0] || i < 1 || i === 5)
                    Row { required property var modelData; spacing: 6; anchors.verticalCenter: parent.verticalCenter
                        Txt { id: a; text: modelData[0]; font.pixelSize: 16; font.weight: 600; color: modelData[2] } Txt { anchors.baseline: a.baseline; text: modelData[1]; font.pixelSize: 13; color: Theme.muted } }
                }
            }
            Row {
                anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 10
                Btn { id: all; property bool sure: false; visible: !!q.s && q.s.tg_ok && q.timed.length > 0 && win.width > 1080; icon: "send"; kind: sure ? "acc" : "solid"; text: sure ? "Передати " + q.timed.length + "? Натисни ще раз" : "Усі в Telegram"
                      tip: "Усі пости з часом — відкладеними в Telegram: вийдуть, навіть коли ПК вимкнений"; onClicked: { if (sure) { sure = false; q.act("pushall") } else { sure = true; calm.restart() } } Timer { id: calm; interval: 4500; onTriggered: all.sure = false } }
                Seg { value: q.flt; items: [{k: "all", t: "Усі"}, {k: "queue", t: "Черга"}, {k: "tg", t: "Telegram"}, {k: "err", t: "Проблеми"}]; onPicked: k => q.flt = k }
                Field { icon: "search"; hint: "Пісня, №, підпис"; width: 200; onEdited: t => q.find = t; onAccepted: q.forceActiveFocus() }
            }
            Rectangle { y: parent.height; width: parent.width; height: 1; color: Theme.line }
        }

        // ---- список ----
        ListView {
            id: list
            x: 8; y: 55; width: Math.max(340, Math.min(480, parent.width * .37)) - 8; height: parent.height - y - 8
            clip: true; model: q.rows; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 200; topMargin: 2; bottomMargin: 8
            delegate: Item {
                id: row
                required property var modelData
                readonly property var p: modelData.p || null
                readonly property bool on: !!p && p.id === q.sel
                width: list.width; height: p ? 68 : 38
                Row { visible: !row.p; x: 10; height: 38; spacing: 10
                    Txt { height: parent.height; topPadding: 8; text: (row.modelData.day || "").toUpperCase(); font.pixelSize: 12; font.weight: 700; font.letterSpacing: .6; color: text.startsWith("СЬОГОДНІ") ? Theme.link : Theme.muted }
                    Rectangle { y: 22; height: 1; width: Math.max(0, row.width - x - 22); color: Theme.line } }
                Rectangle {
                    visible: !!row.p; x: 2; width: parent.width - 14; height: 66; radius: 11
                    color: row.on ? Theme.mix(Theme.card, Theme.accent, .3) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"
                    Rectangle { visible: row.on; width: 3; height: 42; radius: 2; anchors.verticalCenter: parent.verticalCenter; color: Theme.accent }
                    Rectangle { x: 10; y: 7; width: 52; height: 52; radius: 9; color: Theme.dark ? "#1a2438" : "#e6ecf6"
                        Icon { anchors.centerIn: parent; visible: !th.ready; name: row.p && !row.p.songs.length ? "film" : "note"; size: 22; color: Theme.faint }
                        RoundImg { id: th; anchors.fill: parent; radius: 9; source: !row.p ? "" : row.p.probe && row.p.probe.th || (row.p.songs[0] || {}).c || "" } }
                    Column { x: 74; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 74 - rt.width - 20; spacing: 2
                        Txt { width: parent.width; text: !row.p ? "" : (row.p.kind === "tg" ? "" : "№" + row.p.name + " · ") + q.title(row.p); font.weight: 600; font.pixelSize: 14 }
                        Txt { width: parent.width; text: row.p ? (row.p.caption || "").split("\n")[0] || "без підпису" : ""; font.pixelSize: 13; color: Theme.muted } }
                    Column { id: rt; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 4
                        Txt { anchors.right: parent.right; text: row.p && row.p.dt ? row.p.dt.slice(11, 16) : "—"; font.pixelSize: 13; font.weight: 600; color: row.p && row.p.late ? Theme.bad : row.p && row.p.dt ? Theme.link : Theme.muted }
                        Row { anchors.right: parent.right; spacing: 4
                            Tag { visible: !!row.p && row.p.kind === "tg"; text: "Telegram"; ink: Theme.tg } Tag { visible: !!row.p && !!row.p.err; text: "помилка"; ink: Theme.bad } Tag { visible: !!row.p && row.p.target === "test"; text: "тест"; ink: Theme.warn } Tag { visible: !!row.p && !!row.p.probe && !!row.p.probe.sil; text: "без звуку"; ink: Theme.muted } } }
                    HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { q.choose(row.p.id); q.forceActiveFocus() } }
                }
            }
        }
        Bar { view: list }
        Txt { visible: !!q.s && q.s.items.length > 0 && !q.rows.length; x: 8; width: list.width; y: 150; horizontalAlignment: Text.AlignHCenter; text: "Нічого не знайдено"; color: Theme.muted }
        Rectangle { visible: !!q.s && q.s.items.length > 0; x: list.x + list.width + 4; y: 55; width: 1; height: parent.height - 56; color: Theme.line }

        Column { visible: !!q.s && !q.s.items.length; anchors.centerIn: parent; spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "queue"; size: 42; color: Theme.ico; weight: 1.2 }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Черга порожня"; font.pixelSize: 19; font.weight: 600 }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Склади пости у «Пакетно» чи «Новий пост» або надішли файли боту"; color: Theme.muted } }

        // ---- вибраний пост ----
        Flickable {
            id: det
            x: list.x + list.width + 5; y: 55; width: parent.width - x; height: parent.height - y - 1; clip: true; contentHeight: body.height + 40; boundsBehavior: Flickable.StopAtBounds
            visible: !!q.post
            Item {
                id: body
                x: 22; y: 18; width: det.width - 44; height: Math.max(vbox.visible ? vbox.y + vbox.height : 0, side.y + side.height)
                readonly property var p: q.post || {songs: [], caption: "", dt: "", name: "", kind: "queue"}
                readonly property bool tg: p.kind === "tg"
                Txt { height: 34; text: body.tg ? "Відкладений пост" : "Пост №" + body.p.name; font.pixelSize: 19; font.weight: 600; id: ttl }
                Tag { x: ttl.implicitWidth + 12; y: 8; text: body.tg ? "у Telegram" : body.p.tname || ""; visible: !!text; ink: body.tg ? Theme.tg : body.p.target === "test" ? Theme.warn : Theme.muted }
                Row {
                    anchors.right: parent.right; spacing: 7; visible: q.ask === ""
                    Btn { visible: !body.tg; text: "Зараз"; icon: "play"; kind: "acc"; tip: "Опублікувати просто зараз (з підтвердженням)"; onClicked: q.ask = "now" }
                    Btn { visible: !body.tg && !!q.s && q.s.tg_ok && !!body.p.dt; text: "У Telegram"; icon: "send"; tip: "Відкласти в Telegram на цей час — вийде, навіть коли ПК вимкнений"; onClicked: q.act("push", {id: q.sel}) }
                    Btn { visible: !body.tg; icon: "up"; tip: "Вище в черзі"; onClicked: q.act("move", {id: q.sel, dir: "up"}) }
                    Btn { visible: !body.tg; icon: "down"; tip: "Нижче в черзі"; onClicked: q.act("move", {id: q.sel, dir: "down"}) }
                    Btn { icon: "files"; tip: "Відкрити папку поста"; onClicked: q.act("reveal", {id: q.sel}) }
                    Btn { visible: !body.tg; icon: "trash"; kind: "red"; tip: "У кошик (тиждень можна відновити)"; onClicked: q.ask = "del" }
                }
                Rectangle {
                    visible: q.ask !== ""; anchors.right: parent.right; height: 36; width: ar.width + 20; radius: 10; color: Theme.a(q.ask === "del" ? Theme.bad : Theme.accent, .16)
                    Row { id: ar; x: 14; height: parent.height; spacing: 8
                        Txt { height: parent.height; text: q.ask === "del" ? "Прибрати пост у кошик?" : "Опублікувати зараз" + (body.p.tname ? " у " + body.p.tname : "") + "?"; font.weight: 500; font.pixelSize: 13 }
                        Btn { text: "Так"; kind: q.ask === "del" ? "redfill" : "acc"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const w = q.ask; q.ask = ""; App.freeFiles(); q.forceActiveFocus(); q.act(w === "del" ? "trash" : "now", {id: q.sel}) } }
                        Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: q.ask = "" } }
                }
                Rectangle { id: errb; visible: !!body.p.err; y: 48; width: parent.width; height: visible ? et.height + 22 : 0; radius: 12; color: Theme.a(Theme.bad, .13)
                    Icon { x: 13; y: 11; name: "alert"; size: 18; color: Theme.bad } Txt { id: et; x: 42; y: 11; width: parent.width - 56; text: body.p.err || ""; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 } }

                Rectangle {
                    id: vbox
                    readonly property bool wide: poster.ready && poster.wide
                    readonly property bool below: body.width < 640
                    visible: !!body.p.vpath; y: 52 + (errb.visible ? errb.height + 10 : 0); radius: 13; color: "#000"
                    width: below ? body.width : wide ? Math.min(460, body.width * .52) : Math.min(290, body.width * .38); height: below ? 300 : wide ? width * 9 / 16 : Math.min(500, width * 16 / 9)
                    RoundImg { id: poster; anchors.fill: parent; radius: 13; visible: !vid.active; source: body.p.probe && body.p.probe.th || "" }
                    Rectangle { visible: !vid.active; anchors.centerIn: parent; width: 58; height: 58; radius: 29; color: vh.hovered ? Theme.accent : Qt.rgba(0, 0, 0, .6); Icon { anchors.centerIn: parent; name: "play"; size: 28; color: "#fff" }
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
                                Rectangle { y: 4; width: 42; height: 42; radius: 8; color: Theme.dark ? "#1a2438" : "#e6ecf6"; Icon { anchors.centerIn: parent; visible: !cv.ready; name: "note"; size: 19; color: Theme.faint } RoundImg { id: cv; anchors.fill: parent; radius: 8; source: modelData.c || "" } }
                                Column { x: 54; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54 - 96; Row { spacing: 7; Txt { text: modelData.t; font.weight: 600; width: Math.min(implicitWidth, side.width - 210) } Tag { visible: modelData.e8; text: "8D"; ink: Theme.link; anchors.verticalCenter: parent.verticalCenter } } Txt { width: parent.width; text: modelData.a || ""; color: Theme.muted; font.pixelSize: 13 } }
                                Txt { anchors { right: parent.right; rightMargin: 46 } height: parent.height; text: modelData.d ? App.dur(modelData.d) : ""; color: Theme.muted; font.pixelSize: 13 }
                                Rectangle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 34; height: 34; radius: 17; color: on || ph.hovered ? Theme.accent : Theme.fill; Icon { anchors.centerIn: parent; name: on ? "pause" : "play"; size: 17; color: on || ph.hovered ? "#fff" : Theme.text } HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.playSong(modelData.u) } } } }
                        Txt { visible: !body.p.songs.length; text: "Пісень немає"; color: Theme.muted; font.pixelSize: 13 }
                    }
                    Box {
                        icon: "pen"; title: "Підпис"
                        Rectangle { visible: !body.tg; width: parent.width; height: Math.max(92, Math.min(230, cap.contentHeight + 22)); radius: 10; color: Theme.field; border.width: cap.activeFocus ? 1.5 : 1; border.color: cap.activeFocus ? Theme.accent : Theme.line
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
                        Row { visible: !body.tg; spacing: 9
                            DatePick { value: body.p.dt || ""; onPicked: v => q.act("time", {id: q.sel, dt: v}) }
                            Btn { visible: !!body.p.dt; text: "Без часу"; kind: "ghost"; implicitHeight: 34; tip: "Вийде за чергою"; onClicked: q.act("time", {id: q.sel, dt: null}) }
                            Txt { visible: !body.p.dt; height: 34; text: "вийде за чергою"; color: Theme.muted; font.pixelSize: 13 }
                            Tag { visible: !!body.p.late; text: "час минув"; ink: Theme.bad; anchors.verticalCenter: parent.verticalCenter } }
                        Txt { visible: body.tg; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.text2; font.pixelSize: 13
                              text: body.p.dt ? "Вийде " + body.p.dt.slice(8, 10) + "." + body.p.dt.slice(5, 7) + " о " + body.p.dt.slice(11, 16) + " — сам, навіть коли ПК вимкнений. Змінити час чи скасувати можна в самому Telegram." : "" }
                    }
                }
            }
        }
        Bar { view: det }

        // ---- щось робиться ----
        Rectangle {
            visible: !!q.s && !!q.s.job; anchors.fill: parent; radius: 16; color: Theme.a(Theme.bg, .72); z: 20
            MouseArea { anchors.fill: parent; hoverEnabled: true }
            Item { anchors.centerIn: parent; width: 430; height: 96
                Card { anchors.fill: parent; from: Theme.fill; to: Theme.card; border: Theme.line2 }
                Spin { x: 24; anchors.verticalCenter: parent.verticalCenter }
                Column { x: 70; anchors.verticalCenter: parent.verticalCenter; width: 340; spacing: 4; Txt { width: parent.width; text: q.s && q.s.job ? q.s.job.label : ""; font.pixelSize: 16; font.weight: 600 } Txt { width: parent.width; text: q.s && q.s.job ? q.s.job.step || "" : ""; color: Theme.muted; font.pixelSize: 13 } } }
        }
        Spin { anchors.centerIn: parent; visible: !q.s }
    }
}
