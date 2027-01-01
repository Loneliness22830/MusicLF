import QtQuick

// Історія: що вийшло (пости за днями) і як зайшло (статистика)
Item {
    id: h
    property var s: null
    property string sel
    property string view: App.pref("h_view", "posts")
    property string flt: App.pref("h_flt", "all")
    property string find: ""
    property string ask: ""
    property var rows: []
    property var p: null                // вибраний пост докладно
    property var ov: null
    property var cov: ({})
    property var want: []
    property bool coverBusy:false
    property real most: 1
    readonly property var now: new Date()
    function act(op, extra) { App.call("hs", Object.assign({op: op}, extra || {}), r => { if (r.items) take(r) }) }
    function take(r) {
        const was = s && s.job
        s = r
        if (!s.items.some(x => x.id === sel)) { sel = s.items.length ? s.items[0].id : ""; p = null }
        fill(); if (sel && (!p || p.id !== sel || was)) load()
        if (was && !s.job && view === "stats") loadOv()
        if (!s.job && s.msg && s.msg.kind === "ok") { App.toast(s.msg.text, ""); s.msg = null; App.call("hs", {op: "seen"}) }
        poll.interval = s.job ? 800 : 60000; if(App.visualActive)poll.restart()
    }
    function load() { const id = sel; if (id) App.call("hs", {op: "post", id: id}, r => { if (r.ok && id === sel) { p = r.post; if (p.vpath && !p.probe) again.restart() } }) }
    function loadOv() { App.call("hs", {op: "overview"}, r => { if (r.ok) ov = r }) }
    function choose(id) { if (id === sel) return; sel = id; ask = ""; p = null; App.freeFiles(); load() }
    function day(k) {
        const d = new Date(k + "T00:00"), t = new Date(); t.setHours(0, 0, 0, 0); const n = Math.round((t - d) / 864e5)
        return (n === 0 ? "Сьогодні" : n === 1 ? "Вчора" : ["Неділя", "Понеділок", "Вівторок", "Середа", "Четвер", "П’ятниця", "Субота"][d.getDay()]) + " · " + App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1) + (d.getFullYear() !== t.getFullYear() ? "." + d.getFullYear() : "")
    }
    function fill() {
        const q = find.toLowerCase(), out = []; let prev = null, top = 1
        const v = s.items.filter(x => (flt === "all" || (flt === "bot" && x.via === "бот") || (flt === "tg" && x.via === "Telegram") || (flt === "gone" && x.removed) || (flt === "top" && x.views))
                && (!q || (x.title + " " + x.dt.slice(11) + " " + x.dt.slice(8, 10) + "." + x.dt.slice(5, 7) + "." + x.dt.slice(0, 4)).toLowerCase().includes(q)))
            .sort((a, b) => flt === "top" ? (b.views || 0) - (a.views || 0) : b.dt.localeCompare(a.dt))
        v.forEach(x => { const k = x.dt.slice(0, 10); if (flt !== "top" && k !== prev) { out.push({day: day(k)}); prev = k } out.push({p: x}); top = Math.max(top, x.views || 0) })
        most = top; const y = list.contentY; rows = out; list.contentY = Math.max(0, Math.min(y, list.contentHeight - list.height))
    }
    function cover(id) { if (cov[id] === undefined && !want.includes(id)) { want.push(id); if(App.visualActive && !coverBusy)ask1.restart() } }
    Timer { id:ask1; interval:100
        onTriggered:{
            if(!App.visualActive || h.coverBusy || !h.want.length)return
            const ids=h.want.splice(0,32);h.coverBusy=true
            App.call("hs",{op:"covers",ids:ids},r=>{
                h.coverBusy=false
                if(!r.covers)return
                h.cov=Object.assign({},h.cov,r.covers)
                const no=ids.filter(i=>h.cov[i]===undefined)
                h.want=h.want.concat(no.filter(i=>!h.want.includes(i)))
                if(App.visualActive && h.want.length){ask1.interval=no.length?900:100;ask1.restart()}
            })
        }
    }
    Timer { id: again; interval: 1500; onTriggered: h.load() }
    function pollNow(){
        if(!App.visualActive)return

        if(!s || !s.job){act("state");return}
        App.call("hs",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
            else act("state")
        })
    }
    Timer { id:poll; interval:60000; onTriggered:h.pollNow() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive && h.s){h.pollNow();if(h.want.length)ask1.restart()}else{poll.stop();ask1.stop();again.stop()}} }
    onFltChanged: { App.setPref("h_flt", flt); if (s) fill() }
    onFindChanged: searchLater.restart()
    Timer { id:searchLater; interval:100; onTriggered:if(h.s)h.fill() }
    onViewChanged: { App.setPref("h_view", view); App.freeFiles(); if (view === "stats") loadOv() }
    Component.onCompleted: { App.open("hs", null, r => { if (r.items) take(r) }); if (view === "stats") loadOv() }

    Head {
        x: 34; y: 26; width: parent.width - 68; title: "Історія"
        sub: { if (!h.s) return ""; const n = Date.now(), i = h.s.items, d = k => i.filter(x => n - new Date(x.dt) < k * 864e5), v = d(30).filter(x => x.views); return "Вийшло постів: " + App.num(i.length) + " · за тиждень " + d(7).length + ", за місяць " + d(30).length + (v.length ? " · у середньому " + App.num(v.reduce((a, x) => a + x.views, 0) / v.length) + " переглядів" : "") }
        Seg { cell: 34; value: h.view; items: [{k: "posts", t: "Пости", icon: "list"}, {k: "stats", t: "Статистика", icon: "chart"}]; onPicked: k => h.view = k }
        Btn { visible: !!h.s && h.s.tg_ok; implicitHeight: 36; icon: "refresh"; text: "Перегляди"; tip: "Запитати в Telegram свіжі перегляди за 3 тижні"; onClicked: h.act("views") }
        Btn { implicitHeight: 36; icon: "save"; tip: "Уся історія таблицею для Excel: файл history.csv у папці програми"; onClicked: App.call("hs", {op: "export"}) }
    }
    Strip { id: st; x: 34; y: 108; width: parent.width - 68; m: h.s && !h.s.job && h.s.msg ? h.s.msg : null; onSeen: { App.call("hs", {op: "seen"}); h.s = Object.assign({}, h.s, {msg: null}) } }

    // ================= пости =================
    Item {
        id: win
        visible: !!h.s && h.view === "posts"; x: 34; y: st.visible ? st.y + st.height + 12 : 108; width: parent.width - 68; height: parent.height - y - 26
        Card { anchors.fill: parent; radius: Theme.r(16); }
        PulseWave {
            anchors.horizontalCenter: parent.horizontalCenter
            y: emptyHint.y + 20 - height/2; width: parent.width - 36
            height: Math.min(158, width*.23, parent.height*.4)
            visible: emptyHint.visible; hollow: true; opacity: .87
        }
        Column { id: emptyHint; visible: !!h.s && !h.s.items.length; anchors.centerIn: parent; spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "history"; size: 42; color: Theme.ico; weight: 1.2 } Txt { text: "Опублікованих постів ще немає"; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws} Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Історія з'явиться після першої публікації"; color: Theme.muted } }
        Item {
            id: tools
            visible: !!h.s && h.s.items.length > 0; width: parent.width; height: 54
            Seg { x: 12; anchors.verticalCenter: parent.verticalCenter; value: h.flt; items: [{k: "all", t: "Усі"}, {k: "top", t: "За переглядами"}, {k: "bot", t: "Через бота"}, {k: "tg", t: "Через Telegram"}, {k: "gone", t: "Прибрані"}]; onPicked: k => h.flt = k }
            Field { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } icon: "search"; hint: "Пісня або дата (12.12)"; width: 220; onEdited: t => h.find = t }
            Rectangle { y: parent.height; width: parent.width; height: 1; color: Theme.line } }
        ListView {
            id: list
            visible: tools.visible; x: 8; y: 55; width: Math.max(330, Math.min(470, win.width * .37)); height: win.height - 63; clip: true; model: h.rows; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 200; bottomMargin: 8
            delegate: Item { id: r; required property var modelData; readonly property var p: modelData.p || null; readonly property bool on: !!p && p.id === h.sel
                width: list.width; height: p ? 66 : 38
                Component.onCompleted: if (p) h.cover(p.id)
                Row { visible: !r.p; x: 10; height: 38; spacing: 10; Txt { height: 38; topPadding: 8; text: (r.modelData.day || "").toUpperCase(); font.pixelSize: 12; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: Theme.muted } Rectangle { y: 22; height: 1; width: Math.max(0, r.width - x - 22); color: Theme.line } }
                Rectangle { visible: !!r.p; x: 2; width: parent.width - 14; height: 64; radius: Theme.r(11); color: r.on ? Theme.mix(Theme.card, Theme.accent, Theme.selK) : rh.hovered ? Theme.a(Theme.text, .05) : "transparent"; opacity: r.p && r.p.removed ? .6 : 1
                    Rectangle { visible: r.on; width: 3; height: 42; radius: Theme.r(2); anchors.verticalCenter: parent.verticalCenter; color: Theme.meter }
                    Rectangle { x: 10; y: 7; width: 50; height: 50; radius: Theme.r(9); color: Theme.box; Icon { anchors.centerIn: parent; visible: !th.ready; name: "note"; size: 21; color: Theme.faint } RoundImg { id: th; songTitle: r.p && r.p.title || ""; anchors.fill: parent; radius: Theme.r(9); source: r.p && h.cov[r.p.id] || "" } }
                    Column { x: 72; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 72 - rt.width - 20; spacing: 4
                        Txt { width: parent.width; text: r.p ? App.clean(r.p.title) : ""; font.weight: 600 }
                        Row { spacing: 5; Txt { visible: h.flt === "top"; text: r.p ? r.p.dt.slice(8, 10) + "." + r.p.dt.slice(5, 7) : ""; font.pixelSize: 12; color: Theme.muted; rightPadding: 4 } Tag { visible: !!r.p && r.p.via === "Telegram"; text: "Telegram"; ink: Theme.tg } Tag { visible: !!r.p && r.p.test; text: "тест"; ink: Theme.warn } Tag { visible: !!r.p && r.p.removed; text: "прибрано"; ink: Theme.muted } Tag { visible: !!r.p && r.p.best; text: "топ"; ink: Theme.goodInk } Tag { visible: !!r.p && r.p.keep && h.s.auto_del > 0; text: "лишається"; ink: Theme.link } } }
                    Column { id: rt; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 5; width: 62
                        Txt { anchors.right: parent.right; text: r.p ? r.p.dt.slice(11, 16) : ""; font.pixelSize: 13; color: Theme.muted }
                        Txt { visible: !!r.p && !!r.p.views; anchors.right: parent.right; text: r.p && r.p.views ? App.num(r.p.views) : ""; font.pixelSize: 13; font.weight: 600 }
                        Rectangle { visible: !!r.p && !!r.p.views; width: 62; height: 3; radius: Theme.r(2); color: Theme.a(Theme.text, .1); Rectangle { height: 3; radius: Theme.r(2); width: 62 * (r.p && r.p.views || 0) / h.most; color: Theme.meter } } }
                    HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: h.choose(r.p.id) } } }
        }
        Bar { view: list; visible: tools.visible && list.visibleArea.heightRatio < .999 }
        Txt { visible: tools.visible && !h.rows.length; x: 8; width: list.width; y: 150; horizontalAlignment: Text.AlignHCenter; text: "Нічого не знайдено"; color: Theme.muted }
        Rectangle { visible: tools.visible; x: list.x + list.width + 4; y: 55; width: 1; height: parent.height - 56; color: Theme.line }

        Flickable {
            id: det
            visible: tools.visible && !!h.p; x: list.x + list.width + 5; y: 55; width: win.width - x; height: win.height - 56; clip: true; contentHeight: body.height + 40; boundsBehavior: Flickable.StopAtBounds
            Item { id: body
                readonly property var p: h.p || {songs: [], passport: [], dt: "2026-01-01T00:00"}
                readonly property bool below: width < 640
                x: 22; y: 18; width: det.width - 44; height: Math.max(vb.visible ? vb.y + vb.height : 0, side.y + side.height)
                Txt { id: ttl; height: 34; text: body.p.dt.slice(8, 10) + "." + body.p.dt.slice(5, 7) + "." + body.p.dt.slice(0, 4) + " о " + body.p.dt.slice(11, 16); font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                Row { x: ttl.width + 12; y: 8; spacing: 5; Tag { visible: !!body.p.tname && (!body.below || body.width > 560); text: body.p.tname || ""; ink: body.p.test ? Theme.warn : Theme.muted } Tag { visible: !!body.p.removed; text: body.below ? "прибрано" : "прибрано з каналу"; ink: Theme.muted } }
                Row { anchors.right: parent.right; spacing: 7; visible: h.ask === ""
                    Btn { visible: !!body.p.link; icon: "send"; text: body.below ? "" : "У Telegram"; tip: "Відкрити пост у Telegram"; onClicked: backend.web(body.p.link) }
                    Btn { icon: "repeat"; kind: "acc"; text: "Повторити"; tip: "Копія в кінець черги, без часу"; onClicked: h.act("again", {id: h.sel}) }
                    Btn { icon: "calendar"; text: body.below ? "" : "Через місяць"; tip: "Копія в чергу на той самий час через 30 днів (або найближчий вільний)"; onClicked: h.act("month", {id: h.sel}) }
                    Btn { icon: "files"; tip: "Відкрити папку поста"; onClicked: h.act("reveal", {id: h.sel}) }
                    Btn { visible: !!body.p.in_chan && !body.p.removed; icon: "eye"; kind: "red"; tip: "Прибрати пост із каналу"; onClicked: h.ask = "chan" }
                    Btn { icon: "trash"; kind: "red"; tip: "Прибрати з архіву програми (у кошик). Пост у каналі лишиться"; onClicked: h.ask = "del" } }
                Rectangle { visible: h.ask !== ""; anchors.right: parent.right; height: 36; width: ar.width + 20; radius: Theme.r(10); color: Theme.a(Theme.bad, .16)
                    Row { id: ar; x: 14; height: parent.height; spacing: 8; Txt { height: 36; text: h.ask === "chan" ? "Прибрати з каналу? Підписники його більше не побачать" : "Прибрати з архіву? Канал не зміниться"; font.pixelSize: 13; font.weight: 500 }
                        Btn { text: "Так"; kind: "redfill"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { const w = h.ask; h.ask = ""; App.freeFiles(); h.act(w === "chan" ? "chan" : "delete", {id: h.sel}) } } Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: h.ask = "" } } }
                VideoBox { id: vb; visible: !!body.p.vpath; y: 52; path: body.p.vpath || ""; thumb: body.p.probe && body.p.probe.th || ""; width: body.below ? body.width : wide ? Math.min(420, body.width * .48) : Math.min(272, body.width * .36); height: body.below ? 290 : wide ? width * 9 / 16 : Math.min(470, width * 16 / 9) }
                Column { id: side; x: vb.visible && !body.below ? vb.width + 16 : 0; y: vb.visible && body.below ? vb.y + vb.height + 14 : 52; width: body.width - x; spacing: 12
                    Box { icon: "eye"; title: "Як зайшло"
                        Row { spacing: 26; Column { Txt { text: body.p.views !== null && body.p.views !== undefined ? App.num(body.p.views) : "—"; font.pixelSize: Theme.px(37, 32); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws } Txt { text: "переглядів"; font.pixelSize: 12; color: Theme.muted } }
                            Column { anchors.verticalCenter: parent.verticalCenter; spacing: 4; Txt { text: "Вийшов " + h.day(body.p.dt.slice(0, 10)).toLowerCase() + " через " + (body.p.via === "бот" ? "бота" : "Telegram"); font.pixelSize: 13; color: Theme.text2 } Txt { text: "Займає " + (body.p.size || "—"); font.pixelSize: 13; color: Theme.muted } } }
                        Txt { visible: body.p.views === null || body.p.views === undefined; width: parent.width; text: h.s && h.s.tg_ok ? "Перегляди ще не відомі, натисни «Перегляди» вгорі" : "Перегляди видно лише з підключеним Telegram-акаунтом"; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
                        Sw { visible: !!h.s && h.s.auto_del > 0 && !!body.p.in_chan && !body.p.removed; on: !!body.p.keep; text: "Не прибирати автоматично (інші зникають через " + (h.s ? h.s.auto_del : 0) + " дн.)"; onToggled: v => { h.act("keep", {id: h.sel, on: v}); h.p = Object.assign({}, h.p, {keep: v}) } } }
                    Box { icon: "note"; title: "Пісні · " + body.p.songs.length; Repeater { model: body.p.songs; Song { required property var modelData; m: modelData } } Txt { visible: !body.p.songs.length; text: "Пісень немає"; color: Theme.muted; font.pixelSize: 13 } }
                    Box { visible: !!body.p.caption; icon: "pen"; title: "Підпис"; TextEdit { width: parent.width; text: body.p.caption || ""; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: Theme.text; font.family: Theme.font; font.pixelSize: 14; selectionColor: Theme.accent; selectedTextColor: Theme.on } }
                    Box { icon: "info"; title: "Паспорт поста"
                        Repeater { model: body.p.passport; Item { required property var modelData; width: parent.width; height: px.height + 3; Txt { width: 104; text: modelData[0]; font.pixelSize: 12; color: Theme.muted } Txt { id: px; x: 112; width: parent.width - 112; text: modelData[1]; font.pixelSize: 13; color: Theme.text2; wrapMode: Text.Wrap; elide: Text.ElideNone } } }
                        Txt { visible: !body.p.passport.length; width: parent.width; text: "Порожній: пост створено до того, як програма почала це запам'ятовувати"; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone } } }
            }
        }
        Bar { view: det; visible: det.visible && det.visibleArea.heightRatio < .999 }
        Spin { visible: tools.visible && !h.p && h.sel !== ""; x: (list.width + win.width) / 2; y: win.height / 2 }
        Busy { anchors.fill: parent; radius: Theme.r(16); job: h.s ? h.s.job : null }
    }

    // ================= статистика =================
    Loader { active: h.view === "stats"; visible: active; anchors.fill: parent; anchors.topMargin: st.visible ? st.height + 12 : 0; source: "Stats.qml"; onLoaded: item.host = h }
    Spin { anchors.centerIn: parent; visible: !h.s || (h.view === "stats" && !h.ov) }
}
