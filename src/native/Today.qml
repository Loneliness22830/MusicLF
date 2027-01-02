import QtQuick
import QtQuick.Shapes

// Сьогодні: що вийде далі, що потребує уваги, доба, запас, стан системи й тиждень
Item {
    id: t
    property var s: null
    property string ask: ""
    property real skew: 0
    property real now: Date.now()
    property var plan: null
    property int days: 14
    property real lastFullAt: 0
    property bool refreshingSelf: false
    readonly property bool wide: width > (Theme.clay?970:1020)
    readonly property var nx: s ? s.next : null
    readonly property bool late: !!nx && nx.ts < now + skew
    readonly property var ink: ({queue: Theme.accent, tg: Theme.tg, ad: Theme.warn, ask: Theme.ash, test: Theme.warn, bad: Theme.bad, late: Theme.bad, done: Theme.text})
    readonly property var kinds: ({queue: "черга програми", tg: "відкладено в Telegram", ad: "реклама", ask: "питання дня", test: "тестовий канал", bad: "з помилкою", done: "вже вийшло"})
    function act(op, extra) { App.call("td", Object.assign({op: op}, extra || {}), r => { if (r.week !== undefined) take(r) }, t) }
    function take(r) {
        const busy = s && s.job
        s = r; lastFullAt=Date.now(); skew = Math.abs(r.now - Date.now()) < 3000 ? 0 : r.now - Date.now()
        if (busy && !s.job) { plan = null; refreshingSelf=true; App.refresh(); refreshingSelf=false }
        if (!s.job && s.msg && s.msg.kind === "ok") { App.toast(s.msg.text, ""); s.msg = null; App.call("td", {op: "seen"}) }   // збій лишається на сторінці, поки його не прочитають
        poll.interval = s.job ? 700 : s.next && s.next.vpath && !s.next.probe ? 1200 : 20000; if(App.visualActive)poll.restart()
    }
    function openPost(id) { App.openPost(id) }
    function wait(x) {
        x = Math.max(0, Math.round(x / 1000)); const d = Math.floor(x / 86400); x -= d * 86400
        return (d ? d + " дн. " : "") + App.p2(Math.floor(x / 3600)) + ":" + App.p2(Math.floor(x / 60) % 60) + (d ? "" : ":" + App.p2(x % 60))
    }
    Component.onCompleted: App.open("td", null, r => { if (r.week !== undefined) take(r) }, null, t)
    Component.onDestruction: App.cancelCalls(t)
    function pollNow(fresh) {
        if(!App.visualActive)return
        if(!s){act("state");return}
        if(s.job) {
            App.call("td",{op:"progress"},r=>{
                if(!r.ok){if(App.visualActive)poll.restart();return}
                if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
                else act("state")
            },t)
        } else if(!fresh && Date.now()-lastFullAt<20000 && s.next && s.next.vpath && !s.next.probe) {
            App.call("td",{op:"next_preview"},r=>{
                if(!r.ok || !s || !s.next || !r.next || r.next.id!==s.next.id || r.next.ts!==s.next.ts){act("state");return}
                s=Object.assign({},s,{next:r.next})
                poll.interval=r.next.vpath&&!r.next.probe?1200:20000
                if(App.visualActive)poll.restart()
            },t)
        } else act("state")
    }
    Connections {
        target: App
        function onRefresh(){if(App.visualActive && !t.refreshingSelf && t.s && !t.s.job)t.act("state")}
        function onVisualActiveChanged(){if(App.visualActive){t.now=Date.now();if(t.s)t.pollNow(true)}else poll.stop()}
    }
    Timer { id: poll; interval: 20000; onTriggered: t.pollNow(false) }
    Timer { interval: 1000; running: App.visualActive; repeat: true; onTriggered: { t.now = Date.now(); if (t.nx && !t.s.job) { const d = Math.round((t.nx.ts - t.now - t.skew) / 1000); if (d === -3 || d === -20) t.act("state") } } }

    component Panel: Item {
        id: pn
        property string title
        property string note
        property color noteInk: Theme.muted
        default property alias items: pc.data
        property real least: 0
        readonly property real spare: Math.max(0, least - (pc.y + pc.height + 18))
        width: parent ? parent.width : 0; height: pc.y + pc.height + 18 + spare
        Card { anchors.fill: parent; radius: Theme.r(16); }
        Txt { id: pt; x: 20; y: 15; text: pn.title; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(21, 15); visible: !!text }
        Txt { anchors { right: parent.right; rightMargin: 20; baseline: pt.baseline } text: pn.note; color: pn.noteInk; font.pixelSize: 13 }
        Column { id: pc; x: 20; y: pn.title ? 47 : 18; width: parent.width - 40; spacing: 9 }
    }

    Flickable {
        id: page
        anchors.fill: parent; contentHeight: all.y + all.height + 30; boundsBehavior: Flickable.StopAtBounds; clip: true
        Head {
            id: head
            x: 34; y: 26; width: page.width - 68
            title: "Сьогодні"; sub: !t.s ? "" : t.s.day + (t.s.done ? " · вже вийшло постів: " + t.s.done : "")
            Btn { text: "Новий пост"; icon: "new"; kind: "acc"; implicitHeight: 36; onClicked: App.go("new") }
            Btn { visible: !!t.s; implicitHeight: 36; icon: t.s && t.s.paused ? "play" : "moon"; text: t.s && t.s.paused ? "Зняти паузу" : "Пауза на сьогодні"
                  tip: t.s && t.s.paused ? "Пости знову виходитимуть за розкладом" : "Сьогодні більше нічого не вийде, завтра все ввімкнеться саме"
                  onClicked: App.call("app", {op: t.s.paused ? "resume" : "pause_today"}, r => App.refresh()) }
        }
        Column {
            id: all
            x: 34; y: 108; width: page.width - 68; spacing: 14; visible: !!t.s
            Rectangle {
                id: bad
                readonly property var m: t.s && !t.s.job ? t.s.msg : null
                readonly property color c: m && m.kind === "warn" ? Theme.warn : Theme.bad
                visible: !!m; width: parent.width; height: bt.height + 26; radius: Theme.r(13); color: Theme.a(c, .14); border.color: Theme.a(c, .4)
                Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; name: "alert"; size: 19; color: bad.c }
                Txt { id: bt; x: 48; y: 13; width: parent.width - 48 - 130; text: bad.m ? bad.m.text : ""; font.weight: 500; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Btn { anchors { right: parent.right; rightMargin: 9; verticalCenter: parent.verticalCenter } text: "Зрозуміло"; onClicked: t.act("seen") }
            }
            Loader {
                active:Theme.clay && !!t.s;visible:active;width:parent.width;height:active?152:0
                sourceComponent:ClayHero {paused:!!t.s && t.s.paused;subtitle:App.info.chan || "Плануй, слухай, публікуй"}
            }
            Grid {
                id:clayStats
                objectName:"clayDashboardMetrics"
                visible:Theme.clay && !!t.s
                width:parent.width;columns:width>=650?4:2;spacing:14
                Repeater {
                    model:!clayStats.visible?[]:[
                        {label:"Вийшло сьогодні",num:t.s.week?App.num(t.s.done):"—",icon:"done",shade:"#62aab0",dest:"history"},
                        {label:"Постів на тиждень",num:t.s.week?App.num(t.s.week.days.reduce((sum,d)=>sum+d.posts.length,0)):"—",icon:"calendar",shade:"#b7cbd4",dest:"queue"},
                        {label:"Запас контенту",num:t.s.stock?String(t.s.stock.total)+" дн.":"—",icon:"files",shade:"#e2edf2",dest:"batch"},
                        {label:"Підписники",num:t.s.channel && t.s.channel.subs!==null?App.num(t.s.channel.subs):"—",icon:"user",shade:"#9b9ec5",dest:"standby"}]
                    Card {
                        id:metric
                        required property var modelData
                        width:(clayStats.width-(clayStats.columns-1)*clayStats.spacing)/clayStats.columns
                        height:112;radius:Theme.r(13)
                        from:Theme.mix(Theme.card,modelData.shade,Theme.dark?.14:.48);to:Theme.mix(from,Theme.card2,.38)
                        edge:Theme.mix(Theme.edge,modelData.shade,.35)
                        Rectangle {x:12;y:11;width:34;height:34;radius:Theme.r(7);color:Theme.mix(metric.from,Theme.accent,.12)
                            Relief {anchors.fill:parent;tint:parent.color;round:parent.radius;depth:2}
                            Icon {anchors.centerIn:parent;name:metric.modelData.icon;size:19;color:Theme.link;weight:2}
                        }
                        Txt {x:12;y:51;width:parent.width-24;text:metric.modelData.label;font.pixelSize:12;font.weight:600;color:Theme.text2}
                        Txt {x:12;y:72;width:parent.width-24;text:metric.modelData.num;font.family:Theme.head;font.weight:700;font.pixelSize:25;color:Theme.text}
                        HoverHandler {cursorShape:Qt.PointingHandCursor}
                        TapHandler {onTapped:App.go(metric.modelData.dest)}
                    }
                }
            }
            Grid {
                id: top
                width: parent.width; columns: t.wide ? 2 : 1; spacing: 14
                readonly property real lw: t.wide ? Math.round((width - 14) * .635) : width

                // ---------------- ліва колонка ----------------
                Column {
                    width: top.lw; spacing: 14

                    // ---- наступний пост ----
                    Item {
                        id: hero
                        width: parent.width; height: 240
                        readonly property var p: t.nx || {songs: [], name: "", kind: "queue"}
                        readonly property var song: p.songs.filter(x => !x.e8)[0] || p.songs[0] || null
                        readonly property string frame: p.probe && p.probe.th || ""
                        readonly property string cover: (song || {}).c || ""
                        Card {
                            anchors.fill: parent; radius: Theme.r(16)
                            from: Theme.pulse ? Theme.mix(Theme.card, Theme.violet, Theme.dark ? .19 : .08) : Theme.card
                            to: Theme.card2
                            edge: Theme.pulse ? Theme.a(Theme.violet, .62) : Theme.edge
                        }
                        PulseWave {
                            x: 10; y: emptyHint.y + 20 - height/2; width: parent.width - 20
                            height: 102; hollow: true; visible: emptyHint.visible
                        }
                        Column { id: emptyHint; visible: !t.nx; anchors.centerIn: parent; spacing: 8
                            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "queue"; size: 40; color: Theme.ico; weight: 1.2 }
                            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Запланованих постів немає"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                            Txt { anchors.horizontalCenter: parent.horizontalCenter; color: Theme.muted; text: t.s && t.s.week && t.s.week.no_time ? "У черзі є пости без часу: " + t.s.week.no_time + " — признач їм час у «Черзі»" : "Склади пост або надішли файли боту" } }
                        Rectangle {
                            id: pic
                            visible: !!t.nx; x: 18; y: 18; height: parent.height - 36; radius: Theme.r(13); color: Theme.box
                            width: hero.frame ? Math.round(height * 9 / 16) : Math.min(height, hero.width * .3)
                            Icon { anchors.centerIn: parent; visible: !pim.ready; name: hero.song ? "note" : "film"; size: 40; color: Theme.faint; weight: 1.2 }
                            RoundImg { id: pim; songTitle: hero.song && hero.song.t || ""; anchors.fill: parent; radius: Theme.r(13); source: hero.frame || hero.cover }
                            HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: t.openPost(hero.p.id) }
                        }
                        Item {
                            visible: !!t.nx; x: pic.x + pic.width + 22; y: 18; width: parent.width - x - 20; height: parent.height - 36
                            Row { spacing: 7; height: 20
                                Txt { height: 20; text: "НАСТУПНИЙ ПОСТ"; font.pixelSize: 12; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.pulse ? 1.35 : Theme.ls; color: Theme.pulse ? Theme.link : Theme.muted; rightPadding: 4 }
                                Tag { visible: hero.p.kind === "tg"; text: "у Telegram"; ink: Theme.tg }
                                Tag { visible: hero.p.target === "test"; text: "тестовий канал"; ink: Theme.warn }
                                Tag { visible: hero.p.songs.some(x => x.e8); text: "8D"; ink: Theme.link }
                                Tag { visible: !!hero.p.err; text: "помилка"; ink: Theme.bad } }
                            Txt { y: 27; width: parent.width; text: hero.song ? hero.song.t : hero.p.vpath ? "Лише відео" : "Порожній пост"; font.pixelSize: Theme.px(27, 23); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
                            Txt { y: 58; width: parent.width; text: (hero.song && hero.song.a ? hero.song.a + " · " : "") + (hero.p.kind === "tg" ? "вийде сам, навіть коли ПК вимкнений" : "№" + hero.p.name); color: Theme.muted }
                            Txt { id: cd; y: 82; text: !t.nx ? "" : t.late ? (hero.p.err ? "Не вийшов" : t.s.paused ? "На паузі" : "Ось-ось вийде") : t.wait(t.nx.ts - t.now - t.skew); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(t.late ? 34 : 54, t.late ? 28 : 42); color: t.late && hero.p.err ? Theme.badInk : t.s && t.s.paused ? Theme.warnInk : Theme.pulse ? Theme.accent2 : Theme.text; elide: Text.ElideNone }
                            Txt { anchors { left: cd.right; leftMargin: 14; baseline: cd.baseline } width: parent.width - x; text: (t.nx ? t.nx.when : "") + (t.s && t.s.paused && !t.late ? " · на паузі" : ""); color: Theme.text2; font.weight: 500 }
                            Row {
                                id: actions
                                readonly property bool full: Theme.pulse ? parent.width >= publish.width + skip.width + openPost.width + spacing*2 : hero.width > 640
                                visible: hero.p.kind === "queue" && t.ask === ""; anchors.bottom: parent.bottom; spacing: 8
                                Btn { id: publish; text: "Опублікувати зараз"; icon: "play"; kind: "acc"; implicitHeight: 36; onClicked: t.ask = "now" }
                                Btn { id: skip; text: "На наступний вільний час"; implicitHeight: 36; visible: actions.full; tip: "Пост пропускає свій час і стає на найближчий вільний після нього"; onClicked: t.act("skip", {id: hero.p.id}) }
                                Btn { icon: "right"; visible: !actions.full; implicitHeight: 36; tip: "На наступний вільний час"; onClicked: t.act("skip", {id: hero.p.id}) }
                                Btn { id: openPost; text: "Відкрити"; implicitHeight: 36; tip: "Показати цей пост у «Черзі»"; onClicked: t.openPost(hero.p.id) }
                            }
                            Btn { visible: hero.p.kind === "tg"; anchors.bottom: parent.bottom; text: "Відкрити"; implicitHeight: 36; onClicked: t.openPost(hero.p.id) }
                            Rectangle {
                                visible: t.ask === "now" && hero.p.kind === "queue"; anchors.bottom: parent.bottom; height: 40; width: Math.min(parent.width, yn.width + 26); radius: Theme.r(11); color: Theme.a(Theme.accent, .22)
                                Row { id: yn; x: 14; height: parent.height; spacing: 8
                                    Txt { height: parent.height; text: "Опублікувати зараз" + (hero.p.tname && hero.width > 640 ? " у " + hero.p.tname : "") + "?"; font.weight: 500; font.pixelSize: 13 }
                                    Btn { text: "Так"; kind: "acc"; implicitHeight: 30; anchors.verticalCenter: parent.verticalCenter; onClicked: { t.ask = ""; App.freeFiles(); t.act("now", {id: hero.p.id}) } }
                                    Btn { text: "Ні"; kind: "ghost"; implicitHeight: 30; anchors.verticalCenter: parent.verticalCenter; onClicked: t.ask = "" } }
                            }
                        }
                    }

                    // ---- потребує уваги ----
                    Panel {
                        visible: !!t.s && t.s.todo.length > 0
                        title: "Потребує уваги"; note: t.s && t.s.todo.length > 4 ? "ще " + (t.s.todo.length - 4) : ""
                        Repeater { model: t.s ? t.s.todo.slice(0, 4) : []
                            Rectangle { required property var modelData; readonly property color c: modelData.tone === "bad" ? Theme.bad : Theme.warn; readonly property bool can: !!App.ready[modelData.page] || modelData.page === "setup"
                                width: parent.width; height: Math.max(44, tt.height + 22); radius: Theme.r(11); color: Theme.a(c, can && ah.hovered ? .17 : .1)
                                Rectangle { x: 8; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: Theme.r(8); color: Theme.a(parent.c, .2); Icon { anchors.centerIn: parent; name: modelData.icon; size: 16; color: parent.parent.c } }
                                Txt { id: tt; x: 48; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 48 - (parent.can ? 40 : 14); text: modelData.text; font.pixelSize: 13; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.2 }
                                Icon { visible: parent.can; anchors { right: parent.right; rightMargin: 13; verticalCenter: parent.verticalCenter } name: "right"; size: 15; color: Theme.muted }
                                HoverHandler { id: ah; enabled: parent.can; cursorShape: Qt.PointingHandCursor } TapHandler { enabled: parent.can; onTapped: modelData.page === "setup" ? App.askSetup("") : App.go(modelData.page) } } }
                    }
                    Rectangle {
                        visible: !!t.s && !t.s.todo.length; width: parent.width; height: 46; radius: Theme.r(13); color: Theme.a(Theme.good, .1)
                        Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "done"; size: 18; color: Theme.good } Txt { x: 48; height: parent.height; text: "Усе гаразд — нічого робити не треба"; font.weight: 500 }
                    }

                    // ---- доба ----
                    Panel {
                        id: dayBox
                        title: "Доба"; least: t.wide ? rightCol.height - y : 0
                        readonly property var seen: { const k = []; (t.s ? t.s.marks : []).forEach(d => d.marks.forEach(m => { if (!k.includes(m.k)) k.push(m.k) })); return k }
                        Row { parent: dayBox; anchors { right: parent.right; rightMargin: 20 } y: 16; spacing: 14
                            Repeater { model: dayBox.width > 620 ? dayBox.seen : []; Row { required property string modelData; spacing: 6; Rectangle { width: 8; height: 8; radius: Theme.r(4); anchors.verticalCenter: parent.verticalCenter; color: t.ink[modelData] } Txt { text: t.kinds[modelData]; font.pixelSize: 12; color: Theme.muted } } } }
                        Repeater { model: t.s ? t.s.marks : []
                            Item { id: tl
                                required property var modelData; required property int index
                                readonly property real w: width - 98
                                readonly property var put: { const last = [-99, -99]; let dot = -99, was = ""; return modelData.marks.map(m => { const x = m.m / 1440 * w; let k = -1; if (m.t !== was) for (const i of [0, 1]) if (k < 0 && x - last[i] >= 40) { k = i; last[i] = x } was = m.t; dot = Math.max(x, dot + 9); return {x: dot, k: k, m: m, old: modelData.now >= 0 && m.m < modelData.now && m.k !== "done"} }) }
                                readonly property int rows: put.some(p => p.k === 1) ? 2 : 1
                                width: parent.width; height: 18 * rows + 38; transform: Translate { y: Math.min(44, dayBox.spare / 3) * (tl.index + 1) }
                                Txt { y: 18 * tl.rows - 5; text: tl.modelData.name; font.weight: 600; font.pixelSize: 13; color: tl.index ? Theme.text2 : Theme.text }
                                Txt { y: 18 * tl.rows + 12; text: tl.modelData.marks.length ? tl.modelData.marks.length + " " + App.plural(tl.modelData.marks.length, "подія", "події", "подій") : "порожньо"; font.pixelSize: 12; color: Theme.muted }
                                Item { x: 86; y: 18 * tl.rows; width: tl.w; height: 34
                                    Rectangle { y: 3; width: parent.width; height: 6; radius: Theme.r(3); color: Theme.box }
                                    Rectangle { visible: tl.modelData.now >= 0; y: 3; width: parent.width * tl.modelData.now / 1440; height: 6; radius: Theme.r(3); color: Theme.accent }
                                    Repeater { model: 9; Txt { required property int index; x: tl.w * index / 8 - width / 2; y: 16; text: App.p2(index * 3); font.pixelSize: 11; color: Theme.faint } }
                                    Rectangle { visible: tl.modelData.now >= 0; x: parent.width * tl.modelData.now / 1440 - 1; y: -3; width: 2; height: 18; radius: Theme.r(1); color: Theme.text }
                                    Repeater { model: tl.put
                                        Item { required property var modelData; x: modelData.x; z: dh.hovered ? 3 : 1; opacity: modelData.old ? .45 : 1
                                            Rectangle { visible: modelData.k === 1; x: -.5; y: -16; width: 1; height: 18; color: Theme.line2 }
                                            Rectangle { x: -6; y: 0; width: 12; height: 12; radius: Theme.r(6); color: modelData.m.k === "done" ? Theme.mix(Theme.card, Theme.text, .7) : t.ink[modelData.m.k]; border.width: 2.5; border.color: Theme.card; scale: dh.hovered ? 1.35 : 1; Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 110 } } }
                                            Txt { visible: modelData.k >= 0; x: -width / 2; y: modelData.k ? -36 : -19; text: modelData.m.t; font.pixelSize: 12; font.weight: 600; color: modelData.m.k === "done" ? Theme.muted : Theme.text2 }
                                            Item { id: hot; x: -10; y: -6; width: 20; height: 24; HoverHandler { id: dh } Tip { shown: dh.hovered; text: modelData.m.t + " · " + modelData.m.label + (modelData.m.tip ? "\n" + modelData.m.tip : "") } } } }
                                }
                            }
                        }
                    }
                }

                // ---------------- права колонка ----------------
                Column {
                    id: rightCol
                    width: t.wide ? top.width - top.lw - 14 : top.width; spacing: 14
                    Panel {
                        title: "Система"
                        readonly property int off: t.s ? t.s.system.filter(x => x[1] === "bad" || x[1] === "warn").length : 0
                        note: !t.s ? "" : off ? "глянь: " + off : "усе працює"; noteInk: off ? Theme.warnInk : Theme.goodInk
                        Repeater { model: t.s ? t.s.system : []
                            Item { required property var modelData; width: parent.width; height: 24
                                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: Theme.r(4); color: ({good: Theme.good, warn: Theme.warn, bad: Theme.bad})[modelData[1]] || Theme.faint }
                                Txt { id: sn; x: 20; height: 24; text: modelData[0]; font.pixelSize: 13; color: Theme.text2 }
                                Txt { anchors { left: sn.right; leftMargin: 14; right: parent.right } height: 24; horizontalAlignment: Text.AlignRight; text: modelData[2]; font.pixelSize: 13; font.weight: 500; color: modelData[1] === "bad" ? Theme.badInk : modelData[1] === "warn" ? Theme.warnInk : Theme.text } } }
                    }
                    Panel {
                        id: stock
                        readonly property var d: t.s ? t.s.stock : null
                        readonly property color c: d ? ({good: Theme.good, warn: Theme.warn, bad: Theme.bad})[d.tone] : Theme.good
                        visible: !!d; title: "Запас контенту"; note: d ? "до " + d.until : ""
                        Row { spacing: 8; Txt { id: big; text: stock.d ? stock.d.total : ""; font.pixelSize: Theme.px(39, 34); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; color: stock.d && stock.d.tone !== "good" ? (stock.d.tone === "bad" ? Theme.badInk : Theme.warnInk) : Theme.text } Txt { anchors.baseline: big.baseline; text: "дн."; color: Theme.muted } }
                        Rectangle { width: parent.width; height: 8; radius: Theme.r(4); color: Theme.box
                            Rectangle { x: 0; width: parent.width * (stock.d ? stock.d.w1 + stock.d.w2 : 0); height: 8; radius: Theme.r(4); color: Theme.a(stock.c, .38) }
                            Rectangle { width: parent.width * (stock.d ? stock.d.w1 : 0); height: 8; radius: Theme.r(4); color: stock.c } }
                        Repeater { model: stock.d ? [["заплановано", stock.d.planned, 1], ["можна скласти з папок", stock.d.folders, .38]] : []
                            Item { required property var modelData; width: parent.width; height: 20; Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: Theme.r(4); color: Theme.a(stock.c, modelData[2]) } Txt { x: 20; height: 20; text: modelData[0]; font.pixelSize: 13; color: Theme.muted } Txt { anchors.right: parent.right; height: 20; font.pixelSize: 13; font.weight: 500; text: String(modelData[1]).replace(".", ",") + " дн." } } }
                    }
                    Panel {
                        id: ch
                        readonly property var d: t.s ? t.s.channel : null
                        visible: !!d; title: "Канал"; note: d ? "за 7 днів вийшло: " + d.posts : ""
                        Item { width: parent.width; height: 52; visible: !!ch.d && ch.d.subs !== null
                            Row { spacing: 9; Txt { id: sb; text: ch.d && ch.d.subs !== null ? App.num(ch.d.subs) : ""; font.pixelSize: Theme.px(32, 28); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
                                Txt { visible: !!ch.d && ch.d.delta !== null; anchors.baseline: sb.baseline; text: ch.d && ch.d.delta !== null ? (ch.d.delta >= 0 ? "▲ +" : "▼ −") + Math.abs(ch.d.delta) : ""; font.pixelSize: 13; font.weight: 600; color: ch.d && ch.d.delta < 0 ? Theme.warnInk : Theme.goodInk } }
                            Txt { y: 35; text: "підписників, зміна за тиждень"; font.pixelSize: 12; color: Theme.muted }
                            Shape { id: spark; visible: !!ch.d && ch.d.pts.length > 2; anchors.right: parent.right; y: 4; width: Math.min(130, parent.width * .36); height: 42; preferredRendererType: Shape.CurveRenderer
                                ShapePath { strokeColor: Theme.meter; strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathSvg { path: spark.visible ? App.smooth(App.scale(ch.d.pts, spark.width, 4, 38)) : "M0,0" } } } }
                        Txt { visible: !!ch.d && ch.d.subs === null; text: "Підписники з'являться, щойно бот їх порахує"; color: Theme.muted; font.pixelSize: 13 }
                    }

                    // ---- скоро свято ----
                    Panel {
                        visible: !!t.s && t.s.holidays.length > 0; title: "Скоро свято"
                        Repeater { model: t.s ? t.s.holidays : []
                            Item { id: ho; required property var modelData; width: parent.width; height: 46
                                Txt { width: 32; height: parent.height; text: ho.modelData.icon; font.pixelSize: Theme.px(24, 21); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
                                Txt { x: 40; y: 3; width: parent.width - 40 - hb.width - 10; text: ho.modelData.name; font.weight: 600 }
                                Txt { x: 40; y: 23; width: parent.width - 40 - hb.width - 10; text: ho.modelData.when; font.pixelSize: 13; color: Theme.muted }
                                Row { id: hb; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 4
                                    Btn { text: "Зробити пост"; tip: "Підпис: " + ho.modelData.caption + "\n" + ho.modelData.pick + "\nВідео — з папки, час — перша вільна година того дня"; onClicked: t.act("holiday", {id: ho.modelData.id}) }
                                    Btn { icon: "close"; kind: "ghost"; tip: "Не треба, більше не нагадувати"; onClicked: t.act("holiday_skip", {id: ho.modelData.id}) } } } }
                    }
                }
            }

            // ---------------- тиждень ----------------
            Panel {
                id: week
                readonly property var w: t.s ? t.s.week : null
                visible: !!w; title: "Тиждень"; note: !w ? "" : w.empty ? "порожніх днів: " + w.empty : "порожніх днів немає"; noteInk: w && w.empty ? Theme.warnInk : Theme.muted
                Row {
                    id: cols
                    width: parent.width; spacing: 8
                    readonly property int most: week.w ? Math.max(1, ...week.w.days.map(d => Math.min(5, d.posts.length))) : 1
                    Repeater { model: week.w ? week.w.days : []
                        Rectangle { id: dc; required property var modelData; required property int index
                            width: (cols.width - 48) / 7; height: 46 + cols.most * 34 + (week.w.days.some(d => d.posts.length > 5) ? 20 : 0) + 6; radius: Theme.r(12)
                            color: index === 0 ? Theme.a(Theme.accent, Theme.invert ? .5 : .16) : "transparent"; border.width: 1; border.color: index === 0 ? Theme.edge : Theme.line
                            Txt { x: 12; y: 9; text: dc.modelData.name; font.pixelSize: 13; font.weight: 600; color: dc.modelData.off && dc.index > 1 ? Theme.link : Theme.text }
                            Txt { visible: dc.width > 104; anchors { right: parent.right; rightMargin: 12 } y: 10; text: dc.modelData.date; font.pixelSize: 12; color: Theme.muted }
                            Txt { visible: !dc.modelData.posts.length; x: 12; y: 40; width: parent.width - 20; text: dc.modelData.done ? "вийшло: " + dc.modelData.done : "—"; font.pixelSize: 12; color: dc.modelData.done ? Theme.goodInk : Theme.faint }
                            Column { x: 6; y: 38; spacing: 4; width: parent.width - 12
                                Repeater { model: dc.modelData.posts.slice(0, 5)
                                    Rectangle { required property var modelData; readonly property color c: t.ink[modelData.k]; width: parent.width; height: 30; radius: Theme.r(8); color: Theme.a(c, wh.hovered ? .32 : .17)
                                        Rectangle { x: 5; width: 3; height: 16; radius: Theme.r(1.5); anchors.verticalCenter: parent.verticalCenter; color: parent.c }
                                        Txt { id: wt; x: 14; height: parent.height; text: modelData.t; font.pixelSize: 13; font.weight: 600 }
                                        Txt { x: wt.x + wt.width + 7; width: parent.width - x - 6; height: parent.height; text: modelData.title || modelData.n; font.pixelSize: 12; color: Theme.text2; visible: dc.width > 90 }
                                        HoverHandler { id: wh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: t.openPost(modelData.id) }
                                        Tip { shown: wh.hovered; text: modelData.t + " · " + (modelData.title || "без пісні") + (modelData.e8 ? " · 8D" : "") + "\n" + (modelData.k === "tg" ? "уже відкладено в Telegram" : "№" + modelData.n + (modelData.k === "bad" ? " · не вийшов через помилку" : modelData.k === "late" ? " · час минув" : modelData.k === "test" ? " · у тестовий канал" : " · у черзі програми")) } } }
                                Txt { visible: dc.modelData.posts.length > 5; x: 8; text: "ще " + (dc.modelData.posts.length - 5); font.pixelSize: 12; color: Theme.muted } } } }
                }
                Row { visible: !!week.w && week.w.empty > 0 && week.w.no_time > 0; topPadding: 4
                    Btn { text: "Заповнити порожні дні постами без часу (" + (week.w ? week.w.no_time : 0) + ")"; icon: "calendar"; tip: "Пости без часу стануть у порожні дні на звичні години"; onClicked: t.act("fill") } }
            }

            // ---------------- відпустка ----------------
            Panel {
                id: vac
                property bool sure: false
                title: "Відпустка"; note: "усе наперед одним кліком"
                Row { spacing: 10
                    Seg { value: t.days; items: [{k: 7, t: "7 днів"}, {k: 14, t: "14 днів"}, {k: 21, t: "21 день"}]; onPicked: k => { t.days = k; vac.sure = false; if (t.plan) look() } }
                    Btn { visible: !t.plan; text: "Що буде зроблено?"; onClicked: look() } }
                Column { visible: !!t.plan; spacing: 6; width: parent.width; topPadding: 4
                    Repeater { model: !t.plan ? [] : [t.plan.make ? "З файлів у папках буде створено постів: " + t.plan.make + " (" + t.plan.from + " – " + t.plan.to + ")" : "Нових постів не буде: у папках бракує файлів або всі дні вже зайняті",
                            "Уже заплановано на ці дні: " + t.plan.queued, t.plan.tg ? "Усе заплановане піде в Telegram і вийде навіть із вимкненим комп'ютером" : "Telegram-акаунт не підключено: пости вийдуть, лише коли комп'ютер увімкнено"]
                        Row { required property string modelData; spacing: 10; Rectangle { width: 5; height: 5; radius: Theme.r(2.5); y: 8; color: Theme.link } Txt { width: vac.width - 60; text: modelData; font.pixelSize: 13; color: Theme.text2; wrapMode: Text.Wrap; elide: Text.ElideNone } } }
                    Row { spacing: 8; topPadding: 4
                        Btn { enabled: !!t.plan && (t.plan.make > 0 || (t.plan.queued > 0 && t.plan.tg)); kind: "acc"; text: vac.sure ? "Так, підготувати на " + t.days + " днів" : "Підготувати все"; onClicked: { if (vac.sure) { vac.sure = false; t.act("vacation", {days: t.days}) } else vac.sure = true } }
                        Btn { text: vac.sure ? "Ні" : "Сховати"; kind: "ghost"; onClicked: { if (vac.sure) vac.sure = false; else t.plan = null } } } }
            }
        }
    }
    function look() { App.call("td", {op: "vac_plan", days: days}, r => { if (r.ok) plan = r }) }
    Bar { view: page }
    Spin { anchors.centerIn: parent; visible: !t.s }
    Busy { anchors.fill: parent; job: t.s ? t.s.job : null }
}
