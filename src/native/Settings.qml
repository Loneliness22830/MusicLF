import QtQuick

// Налаштування: ліворуч розділи й пошук, праворуч картки. Зміни зберігаються одразу
Item {
    id: w
    property var schema: []
    property var vals: null
    property var defs: ({})
    property var live: null                // «живі» дані карток
    property var job: null
    property var msg: null
    property string sec: App.pref("s_sec", "home")
    property string find: ""
    property string again               // потрібен перезапуск — чому
    property string doing               // яка дія зараз виконується
    property var got: ({})              // відповіді дій: перевірка, приклад питання…
    property string file                // для чого обираємо файл
    readonly property var cur: schema.find(s => s.id === sec) || schema[0] || null
    readonly property var icons: ({home: "grid", channel: "send", sign: "pen", plan: "calendar", publish: "bolt", songs: "note", video: "film", notify: "bell", bot: "bot", content: "star", look: "palette", ui: "menu", storage: "files", system: "shield"})
    readonly property var hits: { const q = find.trim().toLowerCase().split(/\s+/).filter(a => a), out = []; if (!q.length) return out
        schema.forEach(s => s.cards.forEach(c => [[c.title, c.hint]].concat(c.fields.map(f => [f.label, f.help])).forEach((r, i) => { const t = (r[0] + " " + (r[1] || "") + " " + c.title).toLowerCase(); if (q.every(a => t.includes(a)) && !out.some(o => o.s === s.id && o.t === App.clean(r[0]))) out.push({s: s.id, st: s.title, t: App.clean(r[0]), c: i ? App.clean(c.title) : "", y: App.clean(c.title)}) }))); return out.slice(0, 40) }
    function take(r) {
        if (r.defaults) defs = r.defaults
        if (r.values) vals = r.values
        if (r.extra) live = r.extra
        if (r.schema) schema = r.schema      // останнім: картки одразу читають значення
        if (r.job !== undefined) { const was = job; job = r.job; msg = r.msg; if (was && !job && msg && msg.kind === "ok") { App.toast(msg.text, ""); msg = null; App.call("ss", {op: "seen"}) } if (job) poll.restart() }
    }
    function set(key, v) { const o = Object.assign({}, vals); o[key] = v; vals = o; App.call("ss", {op: "set", key: key, value: v, schema: key === "test_channel"}, r => { take(r); if (r.ok === false) load(); else if (key === "ui_scale") again = scaleText; App.refresh() }) }
    readonly property string scaleText: "Новий масштаб застосується після перезапуску програми"
    function reset(keys) { App.call("ss", {op: "reset", keys: keys}, r => { take(r); if (keys.includes("ui_scale")) again = scaleText }) }
    function run(a, data, done) { if (a !== "cover_previews") doing = a; App.call("ss", Object.assign({op: "act", a: a, schema: a === "test_save"}, data || {}), r => { if (doing === a) doing = ""; take(r); if (r.again) again = "Щоб нова версія запрацювала, програму треба перезапустити"; if (done) try { done(r, w) } catch (x) {} }) }     // картку могли вже закрити
    function keep(name, v) { const o = Object.assign({}, got); o[name] = v; got = o }
    function load() { App.call("ss", {op: "state"}, take) }
    function pick(what, kind) { file = what; backend.pickFiles(kind) }
    function open(id) { sec = id; find = ""; fl.contentY = 0; App.setPref("s_sec", id) }
    function goTo(h) { const y = h.y; open(h.s); jump.to = y; jump.restart() }      // знайдене: відкрити розділ і підсвітити картку
    function shown(f) {
        if (!f.show || !vals || !live) return !f.show
        return f.show.split("&").every(p => { if (p === "@pin") return live.pin; if (p[0] === "!") return !vals[p.slice(1)]; if (p.includes("~")) { const [a, b] = p.split("~"); return b.split(",").includes(String(vals[a])) } if (p.includes("=")) { const [a, b] = p.split("="); return String(vals[a]) === b } return !!vals[p] })
    }
    function edited(s) { return !!vals && s.cards.some(c => c.fields.some(f => f.key in defs && f.key !== "paused" && JSON.stringify(vals[f.key]) !== JSON.stringify(defs[f.key]))) }
    Component.onCompleted: App.open("ss", null, take)
    Timer { id: poll; interval: 900; onTriggered: App.call("ss", {op: "state"}, w.take) }
    Connections { target: backend
        function onFilesPicked(json) { const p = JSON.parse(json), f = w.file; w.file = ""
            if (f === "accent") w.run("accent", {color: p[0]}); else if (f === "cover" || f === "logo") w.run(f, {paths: p}, () => { if (f === "cover") w.keep("covers", null) })
            else if (f === "zip") { w.keep("zip", p); w.run("upd_preview", {paths: p, fresh: false}, r => w.keep("upd", r.ok && !r.same ? r : null)) } else if (f === "json") w.run("import", {paths: p}); else if (f === "backup") w.keep("full", p) } }

    Head { x: 34; y: 26; width: parent.width - 68; title: "Налаштування"; sub: "Зміни зберігаються одразу" }

    Item {
        id: win
        visible: !!w.vals; x: 34; y: 108; width: parent.width - 68; height: parent.height - y - 26
        Card { anchors.fill: parent; radius: Theme.r(16); }
        Item { id: nav; width: 236; height: parent.height
            Field { x: 12; y: 12; width: parent.width - 24; icon: "search"; hint: "Знайти налаштування"; text: w.find; onEdited: t => w.find = t }
            ListView { id: nl; x: 8; y: 56; width: parent.width - 16; height: parent.height - 64; clip: true; model: w.schema; boundsBehavior: Flickable.StopAtBounds; spacing: 2
                delegate: Rectangle { id: nr; required property var modelData; readonly property bool on: !w.find && !!w.cur && w.cur.id === modelData.id; width: nl.width; height: 38; radius: Theme.r(10); color: on ? Theme.mix(Theme.card, Theme.accent, .32) : nh.hovered ? Theme.a(Theme.text, .06) : "transparent"
                    Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: w.icons[nr.modelData.id] || "settings"; size: 18; color: nr.on ? Theme.text : Theme.ico } Txt { x: 42; height: 38; width: parent.width - 62; text: nr.modelData.title; font.weight: nr.on ? 600 : 500; font.pixelSize: 14 }
                    Rectangle { visible: w.edited(nr.modelData); anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } width: 6; height: 6; radius: Theme.r(3); color: Theme.a(Theme.link, .8) }
                    HoverHandler { id: nh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: w.open(nr.modelData.id) } } }
            Rectangle { x: parent.width; width: 1; height: parent.height; color: Theme.line } }

        Column { id: bars; x: nav.width + 25; y: 14; width: col.width; spacing: 10      // повідомлення видно завжди, навіть коли сторінку прокручено
            Strip { m: w.again ? {kind: "info", text: w.again} : null; button: "Потім"; action: "Перезапустити"; onSeen: w.again = ""; onActed: backend.restart() }
            Strip { m: !w.job && w.msg ? w.msg : null; onSeen: { w.msg = null; App.call("ss", {op: "seen"}) } }
            Rectangle { visible: !!w.job; width: parent.width; height: 48; radius: Theme.r(12); color: Theme.a(Theme.accent, .13); Spin { x: 14; anchors.verticalCenter: parent.verticalCenter; scale: .8 } Txt { x: 52; height: 48; text: w.job ? w.job.label + "…" : ""; font.weight: 500 } }
        }
        Flickable { id: fl; x: nav.width + 1; y: bars.height ? bars.height + 20 : 0; width: win.width - x; height: parent.height - y; clip: true; contentHeight: col.height + 40; boundsBehavior: Flickable.StopAtBounds
            Column { id: col; x: 24; y: 18; width: Math.min(820, fl.width - 48); spacing: 14
                Column { width: parent.width; spacing: 3; Txt { text: w.find ? "Пошук" : w.cur ? w.cur.title : ""; font.pixelSize: Theme.px(26, 22); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws} Txt { width: parent.width; text: w.find ? (w.hits.length ? "Знайдено: " + w.hits.length : "Нічого не знайдено, спробуй інше слово") : w.cur ? w.cur.desc : ""; color: Theme.muted; font.pixelSize: 13 } }

                Repeater { model: w.find ? w.hits : []
                    Rectangle { required property var modelData; width: col.width; height: 50; radius: Theme.r(11); color: hh.hovered ? Theme.a(Theme.accent, .2) : Theme.box; Icon { x: 15; anchors.verticalCenter: parent.verticalCenter; name: w.icons[modelData.s]; size: 18; color: Theme.link }
                        Column { x: 46; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 60; Txt { width: parent.width; text: modelData.t; font.weight: 600; font.pixelSize: 13 } Txt { width: parent.width; text: modelData.st + (modelData.c ? " · " + modelData.c : ""); font.pixelSize: 12; color: Theme.muted } }
                        HoverHandler { id: hh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: w.goTo(modelData) } } }
                Timer { id: jump; property string to; interval: 80; onTriggered: { for (let i = 0; i < cards.count; i++) { const c = cards.itemAt(i); if (c && c.title === to) { fl.contentY = Math.max(0, Math.min(c.y + col.y - 14, fl.contentHeight - fl.height)); c.flash() } } } }

                Repeater { id: cards; model: w.find || !w.cur ? [] : w.cur.cards
                    Rectangle { id: cd; required property var modelData; readonly property string title: App.clean(modelData.title); function flash() { fa.restart() }
                        width: col.width; height: cc.height + 26; radius: Theme.r(14); color: "transparent"; border.width: glow > 0 ? 3 : 1; border.color: glow > 0 ? Theme.link : Theme.edge; property real glow: 0
                        SequentialAnimation { id: fa; NumberAnimation { target: cd; property: "glow"; to: 1; duration: 150 } PauseAnimation { duration: 700 } NumberAnimation { target: cd; property: "glow"; to: 0; duration: 500 } }
                        Column { id: cc; x: 18; y: 13; width: parent.width - 36; spacing: 0
                            Txt { width: parent.width; text: cd.title; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(21, 15) }
                            Txt { visible: !!cd.modelData.hint; width: parent.width; topPadding: 4; bottomPadding: 4; text: App.clean(cd.modelData.hint); font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.2 }
                            Repeater { model: cd.modelData.fields; Knob { required property var modelData; f: modelData; host: w } }
                            Loader { width: parent.width; active: !!cd.modelData.custom && !!w.live; visible: active; source: "Extra.qml"; onLoaded: { item.host = w; item.kind = cd.modelData.custom } } } } }
            }
        }
        Bar { view: fl; visible: fl.visibleArea.heightRatio < .999 }
    }
    Spin { anchors.centerIn: parent; visible: !w.vals }
}
