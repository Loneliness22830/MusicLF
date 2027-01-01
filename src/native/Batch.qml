import QtQuick

// Пакетно: пропозиції постів із папок. Ліворуч — пости, праворуч — вибраний, унизу — «Створити»
Item {
    id: b
    property var s: null
    property int sel: App.pref("b_sel", 0)
    property string pick: ""           // що змінюємо: "video", "song0", "song1", "d8"
    property string find: ""
    property bool week: false
    property bool inbox: false
    readonly property var it: s && s.items[sel] || null
    readonly property var on: s ? s.items.filter(x => x.on) : []
    readonly property var dates: on.map(x => x.dt).filter(x => x).sort()
    readonly property int past: on.filter(x => gone(x.dt)).length
    readonly property bool has: !!s && (s.videos.length > 0 || s.songs.length > 0)
    readonly property string per: s && s.params ? s.params.per : "1"
    function act(op, extra) { App.call("bs", Object.assign({op: op}, extra || {}), r => { if (r.items) take(r) }) }
    function set(x) { act("item", {i: sel, set: x}) }
    function take(r) {
        const was = s && s.job
        s = r.videos || !s ? r : Object.assign({}, s, r)
        if (sel >= s.items.length) sel = Math.max(0, s.items.length - 1)
        if (was && !r.job) { if(!r.videos)act("refresh"); App.refresh() }
        if (!s.job && s.msg && s.msg.kind === "ok") { App.toast(s.msg.text, ""); s.msg = null; App.call("bs", {op: "seen"}) }
        poll.interval = s.job ? 600 : s.items.some(x => x.video && !s.probe[x.video]) ? 1500 : 30000; if(App.visualActive)poll.restart()
    }
    function gone(v) { return !!v && new Date(v) < new Date() }
    function plain(t) { return String(t || "").replace(/^[^\wа-яіїєґА-ЯІЇЄҐ«]+/, "") }
    readonly property var songsBy: {const m=Object.create(null);if(s)for(const x of s.songs)m[x.rel]=x;return m}
    readonly property var videosBy: {const m=Object.create(null);if(s)for(const x of s.videos)m[x.rel]=x;return m}
    readonly property var usedByPath: {
        const m=Object.create(null)
        if(s)for(let i=0;i<s.items.length;i++){
            const x=s.items[i];if(i===sel || !x.on)continue
            for(const rel of [x.video,x.d8].concat(x.songs || []))if(rel && !(rel in m))m[rel]=i+1
        }
        return m
    }
    function song(rel) { return songsBy[rel] || null }
    function video(rel) { return videosBy[rel] || null }
    function probe(rel) { return s && rel && s.probe[rel] || null }
    function stem(n) { return n.replace(/\.[^.]+$/, "") }
    function usedBy(rel) { return usedByPath[rel] || 0 }
    function songLine(x) { return (x.songs.map(r => { const g = song(r); return g ? (g.a ? g.a + " — " : "") + g.t : "файлу немає" }).join(" + ") || "без пісні") + (x.d8 !== null && x.d8 !== undefined ? " + 8D" : "") }
    function when(v) {
        if (!v) return "без часу, за чергою"
        const d = new Date(v), a = new Date(); a.setHours(0, 0, 0, 0); const z = new Date(v); z.setHours(0, 0, 0, 0); const k = Math.round((z - a) / 864e5)
        return (k === 0 ? "сьогодні" : k === 1 ? "завтра" : ["нд", "пн", "вт", "ср", "чт", "пт", "сб"][d.getDay()] + " " + App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1)) + " о " + v.slice(11, 16)
    }
    function size(n) { return n > 1e9 ? (n / 1e9).toFixed(1).replace(".", ",") + " ГБ" : Math.max(1, Math.round(n / 1e6)) + " МБ" }
    onSelChanged: { pick = ""; find = ""; App.setPref("b_sel", sel); App.freeFiles() }
    Component.onCompleted: App.open("bs", null, r => { if (r.items) take(r) })
    function pollNow() {
        if(!App.visualActive)return
        if(!s || !s.job){act("state",{full:false});return}
        App.call("bs",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
            else act("state",{full:true})
        })
    }
    Timer { id: poll; interval: 30000; onTriggered:b.pollNow() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive && b.s)b.pollNow();else poll.stop()} }
    focus: true
    Keys.onDownPressed: { sel = Math.min(s.items.length - 1, sel + 1); list.positionViewAtIndex(sel, ListView.Contain) }
    Keys.onUpPressed: { sel = Math.max(0, sel - 1); list.positionViewAtIndex(sel, ListView.Contain) }

    Head {
        id: head
        x: 34; y: 26; width: parent.width - 68; title: "Пакетно"
        sub: !b.s ? "" : "У папках: відео " + b.s.counts.videos + ", пісень " + b.s.counts.songs + (b.s.counts.dup ? " · уже в постах " + b.s.counts.dup : "") + (b.s.counts.silent ? " · без звуку " + b.s.counts.silent + ", їх не пропоную" : "") + (b.s.counts.busy ? " · ще копіюються " + b.s.counts.busy : "")
        Btn { visible: !!b.s && !!b.s.week; icon: "bolt"; kind: b.week ? "acc" : "solid"; implicitHeight: 36; text: !visible ? "" : b.week ? "Створити " + b.s.week.n + " на тиждень? Натисни ще раз" : "Усе на тиждень"
              tip: !visible ? "" : "Постів: " + b.s.week.n + ", з " + b.s.week.from + " по " + b.s.week.to + ". Стануть у твої звичні години, зайняті пропускаються"; onClicked: { if (b.week) { b.week = false; App.freeFiles(); b.act("week") } else { b.week = true; calm.restart() } } Timer { id: calm; interval: 4500; onTriggered: b.week = false } }
        Drop { height: 36; icon: "files"; text: "Папки"; items: !b.s ? [] : [{k: "video", t: "Відео для постів", sub: b.s.dirs.video, icon: "film"}, {k: "music", t: "Пісні для постів", sub: b.s.dirs.music, icon: "note"}, {k: "inbox", t: "Усе підряд", sub: b.s.dirs.inbox + (b.s.counts.inbox ? " · " + b.s.counts.inbox : ""), icon: "inbox"}]; menuWidth: 270; onPicked: k => App.call("bs", {op: "open", which: k}); }
        Btn { icon: "refresh"; implicitHeight: 36; tip: "Перечитати папки"; onClicked: b.act("refresh") }
    }

    Item {
        id: win
        x: 34; y: 108; width: parent.width - 68; height: parent.height - y - 26; visible: !!b.s
        Card { anchors.fill: parent; radius: Theme.r(16); }

        PulseWave {
            anchors.horizontalCenter: parent.horizontalCenter
            y: emptyHint.y + 20 - height/2; width: parent.width - 36
            height: Math.min(158, width*.23, parent.height*.4)
            visible: emptyHint.visible; hollow: true; opacity: .87
        }
        Column { id: emptyHint; visible: !b.has; anchors.centerIn: parent; spacing: 9; width: 460
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "batch"; size: 42; color: Theme.ico; weight: 1.2 }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "У папках поки порожньо"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.3; color: Theme.muted; text: b.s ? "Відео (mp4) клади в папку «" + b.s.dirs.video + "», пісні (mp3) — у «" + b.s.dirs.music + "». Або надішли їх боту в Telegram." : "" }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 8; topPadding: 6; Btn { text: "Відкрити папку відео"; onClicked: b.act("open", {which: "video"}) } Btn { text: "Відкрити папку пісень"; onClicked: b.act("open", {which: "music"}) } } }

        // ---- параметри ----
        Flow {
            id: par
            visible: b.has; x: 16; y: 12; width: parent.width - 32; spacing: 9
            readonly property var p: b.s && b.s.params || {times: []}
            Seg { value: b.per; items: b.s ? Object.keys(b.s.per_names).map(k => ({k: k, t: b.s.per_names[k]})) : []; onPicked: k => b.act("params", {set: {per: k}}) }
            Drop { tip: "Як добирати пісню до відео"; value: par.p.mode || ""; items: b.s ? Object.keys(b.s.modes).map(k => ({k: k, t: b.plain(b.s.modes[k])})) : []; onPicked: k => b.act("params", {set: {mode: k}}) }
            Rectangle { width: 148; height: 32; color: Theme.card; border.color: Theme.edge
                Btn { width: 32; kind: "ghost"; text: ""; Txt { anchors.centerIn: parent; text: "−"; font.pixelSize: Theme.px(20, 17); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; color: Theme.muted } enabled: par.p.count > 1; tip: "Менше постів"; onClicked: b.act("params", {set: {count: par.p.count - 1}}) }
                Txt { anchors.centerIn: parent; text: "постів " + (par.p.count || 0) + " із " + (par.p.max || 0); font.pixelSize: 13; font.weight: 500 }
                Btn { x: parent.width - 32; width: 32; kind: "ghost"; Txt { anchors.centerIn: parent; text: "+"; font.pixelSize: Theme.px(20, 17); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; color: Theme.muted } enabled: par.p.count < par.p.max; tip: "Більше постів"; onClicked: b.act("params", {set: {count: par.p.count + 1}}) } }
            Row { spacing: 7; Txt { height: 32; text: "з"; color: Theme.muted; font.pixelSize: 13 } DatePick { onlyDay: true; value: par.p.start || ""; onPicked: v => b.act("params", {set: {start: v}}) } }
            Row { spacing: 7; Txt { height: 32; text: "о"; color: Theme.muted; font.pixelSize: 13 } Times { width: Math.min(420, 90 * ((par.p.times || []).length + 1) + 30); value: par.p.times || []; onChanged: l => b.act("params", {set: {times: l}}) } }
            Btn { icon: "dice"; text: "Інші варіанти"; tip: "Скласти пропозиції заново, з іншими парами"; onClicked: b.act("again") }
        }
        Column {
            id: bans
            visible: b.has; x: 16; y: par.y + par.height + 10; width: parent.width - 32; spacing: 8
            Strip { m: b.s && !b.s.job && b.s.msg ? b.s.msg : null; onSeen: { App.call("bs", {op: "seen"}); b.s = Object.assign({}, b.s, {msg: null}) } }
            Strip { m: b.s && b.s.new ? {kind: "info", text: "У папках з'явились нові файли: " + b.s.new} : null; button: ""; action: "Скласти з ними"; onActed: b.act("again") }
            Strip { m: b.s && b.s.counts.inbox && !b.inbox ? {kind: "info", text: "У папці «" + b.s.dirs.inbox + "» чекають файли: " + b.s.counts.inbox + ". Розкласти їх по папках відео й пісень?"} : null; button: "Не зараз"; action: "Розкласти"; onSeen: b.inbox = true; onActed: b.act("inbox") }
        }
        Rectangle { id: ln; visible: b.has; y: bans.y + (bans.height ? bans.height + 10 : 0); width: parent.width; height: 1; color: Theme.line }

        // ---- список постів ----
        Item {
            id: lh
            visible: b.has; x: 8; y: ln.y + 1; width: Math.max(320, Math.min(470, win.width * .36)); height: 42
            Txt { x: 10; height: parent.height; text: "Буде постів: " + b.on.length + " із " + (b.s ? b.s.items.length : 0); font.pixelSize: 13; color: Theme.muted }
            Row { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2; Btn { text: "усі"; kind: "ghost"; pad: 9; implicitHeight: 28; onClicked: b.act("all", {on: true}) } Btn { text: "жоден"; kind: "ghost"; pad: 9; implicitHeight: 28; onClicked: b.act("all", {on: false}) } }
        }
        ListView {
            id: list
            visible: b.has; x: 8; y: lh.y + lh.height; width: lh.width; height: foot.y - y; clip: true; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 300; bottomMargin: 10
            model: b.s ? b.s.items.length : 0
            delegate: Item {
                id: row
                required property int index
                readonly property var it: b.s && b.s.items[index] || {songs: [], video: "", on: false, dt: ""}
                readonly property var v: it.video ? b.video(it.video) : null
                readonly property var pr: b.probe(it.video)
                width: list.width; height: 72
                Rectangle {
                    x: 2; width: parent.width - 14; height: 70; radius: Theme.r(11); color: row.index === b.sel ? Theme.mix(Theme.card, Theme.accent, Theme.selK) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"
                    Rectangle { visible: row.index === b.sel; width: 3; height: 44; radius: Theme.r(2); anchors.verticalCenter: parent.verticalCenter; color: Theme.meter }
                    Item { anchors.fill: parent; opacity: row.it.on ? 1 : .4
                        Txt { x: 8; width: 22; height: parent.height; horizontalAlignment: Text.AlignHCenter; text: row.index + 1; font.pixelSize: 12; color: Theme.muted }
                        Rectangle { x: 36; y: 8; width: 54; height: 54; radius: Theme.r(9); color: Theme.box; Icon { anchors.centerIn: parent; visible: !th.ready; name: "film"; size: 21; color: Theme.faint } RoundImg { id: th; anchors.fill: parent; radius: Theme.r(9); source: row.pr && row.pr.th || "" } }
                        Column { x: 102; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 102 - 56; spacing: 1
                            Txt { width: parent.width; text: row.v ? b.stem(row.v.name) : row.it.video ? "відео немає" : "без відео"; font.weight: 600 }
                            Txt { width: parent.width; text: b.songLine(row.it); font.pixelSize: 13; color: Theme.muted }
                            Txt { width: parent.width; text: b.when(row.it.dt); font.pixelSize: 12; font.weight: 500; color: b.gone(row.it.dt) ? Theme.warnInk : row.it.dt ? Theme.link : Theme.muted } } }
                    HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { b.sel = row.index; b.forceActiveFocus() } }
                    Sw { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } on: row.it.on; onToggled: v => b.act("item", {i: row.index, set: {on: v}}) }
                }
            }
            footer: Item { width: list.width; height: 50; Btn { x: 10; y: 8; width: parent.width - 34; icon: "plus"; text: "Ще пост"; kind: "ghost"; onClicked: b.act("add") } }
        }
        Bar { view: list; visible: b.has && list.visibleArea.heightRatio < .999 }
        Rectangle { visible: b.has; x: lh.x + lh.width + 4; y: ln.y; width: 1; height: foot.y - y; color: Theme.line }

        // ---- вибраний пост ----
        component Picker: Column {
            id: pk
            property string kind
            readonly property var pool: { const f = b.find.toLowerCase()
                const all = pk.kind === "video" ? b.s.videos : pk.kind === "d8" ? b.s.songs.filter(x => x.e8) : b.s.songs.filter(x => b.per !== "8d" || !x.e8)
                const out = all.filter(x => !f || (pk.kind === "video" ? x.name : x.t + " " + x.a).toLowerCase().includes(f)); return pk.kind === "d8" && !f ? [{rel: ""}].concat(out) : out }
            readonly property string cur: !b.it ? "" : kind === "video" ? b.it.video : kind === "d8" ? b.it.d8 : b.it.songs[Number(kind.slice(4))] || ""
            width: parent ? parent.width : 0; spacing: 7
            Field { width: parent.width; icon: "search"; hint: pk.kind === "video" ? "Пошук відео" : "Пошук пісні чи виконавця"; onEdited: t => b.find = t }
            Rectangle { width: parent.width; height: Math.min(286, Math.max(1, pl.count) * 48 + 8); radius: Theme.r(10); color: Theme.field
                Txt { visible: !pl.count; anchors.centerIn: parent; text: "Нічого не знайдено"; color: Theme.muted; font.pixelSize: 13 }
                ListView { id: pl; anchors { fill: parent; margins: 4 } clip: true; boundsBehavior: Flickable.StopAtBounds; model: pk.pool
                    delegate: Rectangle { id: pr; required property var modelData; readonly property bool cur: modelData.rel === pk.cur; readonly property int used: modelData.rel ? b.usedBy(modelData.rel) : 0
                        width: pl.width - 8; height: 48; radius: Theme.r(9); color: cur ? Theme.a(Theme.accent, .2) : lh2.hovered ? Theme.a(Theme.text, .06) : "transparent"
                        HoverHandler { id: lh2; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: { const k = pk.kind, r = pr.modelData.rel; b.pick = ""; App.freeFiles(); if (k === "video") b.set({video: r}); else if (k === "d8") b.set({d8: r}); else b.set({song: r, j: Number(k.slice(4))}) } }
                        Song { visible: pk.kind !== "video" && !!pr.modelData.rel; x: 6; width: parent.width - 18; side: 38; m: pk.kind !== "video" ? pr.modelData : null; note: pr.used ? "уже в пості " + pr.used : ""; opacity: pr.used ? .5 : 1 }
                        Row { visible: pk.kind === "video" || !pr.modelData.rel; x: 6; height: 48; spacing: 12; opacity: pr.used ? .5 : 1
                            Rectangle { width: 38; height: 38; radius: Theme.r(8); anchors.verticalCenter: parent.verticalCenter; color: Theme.box; Icon { anchors.centerIn: parent; name: pr.modelData.rel ? "film" : "wave"; size: 17; color: Theme.faint } RoundImg { anchors.fill: parent; radius: Theme.r(8); source: (b.probe(pr.modelData.rel) || {}).th || "" } }
                            Column { anchors.verticalCenter: parent.verticalCenter; Txt { width: pr.width - 70; text: pr.modelData.rel ? b.stem(pr.modelData.name || "") : "Зробить програма"; font.weight: 600 } Txt { width: pr.width - 70; font.pixelSize: 13; color: Theme.muted; text: !pr.modelData.rel ? "8D з пісні цього поста" + (b.s.ffmpeg ? "" : ", потрібен ffmpeg") : [(b.probe(pr.modelData.rel) || {}).dur ? App.dur(b.probe(pr.modelData.rel).dur) : "", b.size(pr.modelData.size || 0), pr.used ? "уже в пості " + pr.used : ""].filter(x => x).join(" · ") } } } } }
                Bar { view: pl } }
        }
        component Sect: Box { id: sc; property string kind; property bool can: true; property bool reroll: false
            Row { parent: sc; anchors { right: parent.right; rightMargin: 8 } y: 5; spacing: 2
                Btn { visible: sc.reroll; icon: "dice"; text: "Інша"; kind: "ghost"; pad: 9; implicitHeight: 27; tip: "Інша вільна пісня навмання"; onClicked: { App.stopSounds(); b.act("reroll", {i: b.sel}) } }
                Btn { visible: sc.can; text: b.pick === sc.kind ? "Згорнути" : "Змінити"; kind: "ghost"; pad: 9; implicitHeight: 27; onClicked: { b.find = ""; b.pick = b.pick === sc.kind ? "" : sc.kind } } }
        }
        Flickable {
            id: det
            visible: b.has && !!b.it; x: lh.x + lh.width + 5; y: ln.y + 1; width: win.width - x; height: foot.y - y; clip: true; contentHeight: body.height + 36; boundsBehavior: Flickable.StopAtBounds
            Item {
                id: body
                readonly property var it: b.it || {songs: [], video: "", on: false, dt: "", why: [], d8: null}
                readonly property var v: it.video ? b.video(it.video) : null
                readonly property var pr: b.probe(it.video)
                readonly property bool below: width < 600
                x: 20; y: 14; width: det.width - 40; height: Math.max(vb.visible ? vb.y + vb.height : 0, side.y + side.height)
                Txt { id: tt; height: 32; text: "Пост " + (b.sel + 1); font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                Flow { id: whys; x: tt.width + 14; y: 7; width: parent.width - x - 130; height: 19; clip: true; spacing: 6; Repeater { model: body.it.why || []; Tag { required property string modelData; most: whys.width; text: modelData; ink: /пасує|вже ставив|зайшло/.test(modelData) ? Theme.goodInk : Theme.muted } } }
                Sw { anchors.right: parent.right; y: 1; on: body.it.on; text: body.it.on ? "створити" : "пропустити"; onToggled: v => b.set({on: v}) }
                VideoBox { id: vb; visible: !!body.v; y: 44; path: body.v ? App.root(body.v.rel) : ""; thumb: body.pr && body.pr.th || ""
                    width: body.below ? body.width : wide ? Math.min(420, body.width * .48) : Math.min(262, body.width * .36); height: body.below ? 280 : wide ? width * 9 / 16 : Math.min(450, width * 16 / 9) }
                Column {
                    id: side
                    x: vb.visible && !body.below ? vb.width + 16 : 0; y: vb.visible && body.below ? vb.y + vb.height + 12 : 44; width: body.width - x; spacing: 11
                    Sect { kind: "video"; icon: "film"; title: "Відео"
                        Txt { width: parent.width; text: body.v ? body.v.name : "Пост без відео"; font.weight: 600; elide: Text.ElideMiddle; color: body.v ? Theme.text : Theme.muted }
                        Row { visible: !!body.v; spacing: 9; Txt { text: body.v ? [(body.pr && body.pr.dur ? App.dur(body.pr.dur) : ""), b.size(body.v.size)].filter(x => x).join(" · ") : ""; color: Theme.muted; font.pixelSize: 13 } Tag { visible: !!body.pr && body.pr.sil === false; text: "зі звуком"; ink: Theme.goodInk } Txt { visible: !!body.v && !body.pr; text: "перевіряю звук…"; color: Theme.muted; font.pixelSize: 13 } }
                        Loader { width: parent.width; active: b.pick === "video"; visible: active; sourceComponent: Picker { kind: "video" } } }
                    Repeater { model: b.per === "2" ? 2 : 1
                        Sect { id: ss; required property int index; readonly property var g: body.it.songs[index] ? b.song(body.it.songs[index]) : null; kind: "song" + index; icon: "note"; title: b.per === "2" ? "Пісня " + (index + 1) : "Пісня"; reroll: index === 0
                            Song { visible: !!ss.g; m: ss.g } Txt { visible: !ss.g; text: "не обрано"; color: Theme.muted; font.pixelSize: 13 }
                            Loader { width: parent.width; active: b.pick === ss.kind; visible: active; sourceComponent: Picker { kind: ss.kind } } } }
                    Sect { id: d8; visible: body.it.d8 !== null && body.it.d8 !== undefined; kind: "d8"; icon: "wave"; title: "8D-версія"; readonly property var g: body.it.d8 ? b.song(body.it.d8) : null
                        Song { visible: !!d8.g; m: d8.g } Txt { visible: !d8.g; text: "Зробить програма з пісні вище" + (b.s && b.s.ffmpeg ? "" : " (потрібен ffmpeg)"); color: Theme.muted; font.pixelSize: 13 }
                        Loader { width: parent.width; active: b.pick === "d8"; visible: active; sourceComponent: Picker { kind: "d8" } } }
                    Box { icon: "calendar"; title: "Коли"
                        Row { spacing: 9; DatePick { value: body.it.dt || ""; onPicked: v => b.set({dt: v}) }
                            Btn { visible: !!body.it.dt; text: "Без часу"; kind: "ghost"; implicitHeight: 34; tip: "Вийде за чергою"; onClicked: b.set({dt: ""}) }
                            Txt { height: 34; visible: !body.it.dt || b.gone(body.it.dt); text: body.it.dt ? "час уже минув" : "вийде за чергою"; color: body.it.dt ? Theme.warnInk : Theme.muted; font.pixelSize: 13 } } }
                }
            }
        }
        Bar { view: det; visible: b.has && det.visibleArea.heightRatio < .999 }

        // ---- низ ----
        Item {
            id: foot
            visible: b.has; width: parent.width; height: Math.max(62, er.visible ? er.height + 70 : 62); y: parent.height - height
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Column { id: er; visible: !!b.s && (b.s.errors.length > 0 || b.past > 0); x: 18; y: 10; width: parent.width - 36; spacing: 3
                Repeater { model: b.s ? b.s.errors.slice(0, 3) : []; Txt { required property string modelData; width: er.width; text: modelData; color: Theme.badInk; font.pixelSize: 13 } }
                Txt { visible: b.past > 0; text: "Час минув у постів: " + b.past + ". Вони вийдуть одразу після створення."; color: Theme.warnInk; font.pixelSize: 13 } }
            Txt { x: 18; height: 62; anchors.bottom: parent.bottom; width: parent.width - fr.width - 50; color: Theme.muted; font.pixelSize: 13
                readonly property int make8: b.on.filter(x => x.d8 === "").length
                text: !b.on.length ? "Увімкни хоч один пост" : (b.dates.length ? b.when(b.dates[0]) + (b.dates.length > 1 ? " → " + b.when(b.dates[b.dates.length - 1]) : "") : "без часу, за чергою") + (make8 ? " · 8D зробить програма: " + make8 : "") + " · файли переїдуть у пости" }
            Row { id: fr; anchors { right: parent.right; rightMargin: 14; bottom: parent.bottom; bottomMargin: 11 } spacing: 12
                Seg { anchors.verticalCenter: parent.verticalCenter; visible: !!b.s && b.s.has_test; value: b.s ? b.s.target : "main"; items: [{k: "main", t: "Основний"}, {k: "test", t: "Тестовий"}]; onPicked: k => b.act("target", {target: k, push: b.s.push}) }
                Sw { anchors.verticalCenter: parent.verticalCenter; visible: !!b.s && b.s.tg_ok && b.dates.length > 0; text: "одразу в Telegram"; on: !!b.s && b.s.push; onToggled: v => b.act("target", {target: b.s.target, push: v}) }
                Btn { implicitHeight: 40; pad: 20; kind: "acc"; enabled: b.on.length > 0 && !!b.s && !b.s.errors.length && !b.s.job; text: "Створити " + b.on.length + " " + App.plural(b.on.length, "пост", "пости", "постів"); onClicked: { App.freeFiles(); b.act("create", {push: b.s.push}) } } }
        }
        Busy { anchors.fill: parent; radius: Theme.r(16); job: b.s && b.s.job ? {label: "Створюю пости…", step: b.s.job.step, part: Math.min(.96, (b.s.job.n || 0) / Math.max(1, b.s.job.total || 1))} : null }
    }
    Spin { anchors.centerIn: parent; visible: !b.s }
}
