import QtQuick

// Реклама: ліворуч замовлення, посередині редактор, праворуч — як побачать підписники
Item {
    id: w
    property var s: null
    property string sel: "new"
    property string flt: App.pref("a_flt", "all")
    property string find: ""
    property string ask: ""
    property var f: null               // форма нової чи незапланованої реклами (null — уже опублікована)
    property string fid
    property bool dirty: false
    property bool custom: false
    property var chk: null             // перевірка тексту: html, помилки, посилання
    property var link: null            // [початок, кінець] виділеного для посилання
    property bool spoil: false
    property var rows: []
    readonly property int near: 30
    signal formLoaded()                // форму замінено цілком: поля вводу беруть нові значення
    readonly property var cur: s && sel !== "new" ? s.items.find(x => x.id === sel) || null : null
    readonly property bool wide: width > 1120
    readonly property var pre: s && f ? s.presets.find(p => p[2] === !!f.pin && (!p[2] || p[3] === +f.unpin) && p[4] === +f.del) || null : null
    readonly property bool past: !!f && f.mode === "later" && (!f.date || !f.time || new Date(f.date + "T" + f.time) <= new Date())
    readonly property string why: !f ? "" : !(f.text.trim() || f.photo) ? "Додай текст або картинку" : chk && chk.errors.length ? chk.errors[0] : past ? "Обери час у майбутньому" : f.mode === "now" && !s.configured ? "Спершу вкажи бота й канал у налаштуваннях" : ""
    readonly property var stt: ({scheduled: "заплановано", error: "помилка", missed: "пропущено", sending: "публікується", sent: "вийшла"})

    function act(op, extra) { App.call("as", Object.assign({op: op}, extra || {}), r => { if (r.items) take(r) }) }
    function take(r) {
        const was = s && s.job
        s = r
        if (r.sel) { sel = r.sel; fid = "" ; dirty = false; App.refresh() }
        if (sel !== "new" && !s.items.some(x => x.id === sel)) { sel = "new"; fid = "" }
        if (was && !s.job) { fid = ""; App.refresh() }
        load(); fill()
        if (!s.job && s.msg && s.msg.kind === "ok") { App.toast(s.msg.text, ""); s.msg = null; App.call("as", {op: "seen"}) }
        poll.interval = s.job ? 800 : 30000; if(App.visualActive)poll.restart()
    }
    function iso(d) { return d.getFullYear() + "-" + App.p2(d.getMonth() + 1) + "-" + App.p2(d.getDate()) + "T" + App.p2(d.getHours()) + ":" + App.p2(d.getMinutes()) }
    function free(from, own) {                 // найближче вікно, де ±30 хв немає інших постів
        let d = from ? new Date(from) : new Date(Date.now() + 36e5); d.setSeconds(0, 0); d.setMinutes(Math.ceil(d.getMinutes() / 15) * 15)
        const busy = s.busy.filter(b => b.id !== own).map(b => +new Date(b.dt))
        for (let i = 0; i < 960; i++, d = new Date(+d + 9e5)) { if (+d < Date.now() + 3e5 || d.getHours() < 9 || d.getHours() > 22) continue; if (!busy.some(t => Math.abs(t - d) < near * 6e4)) return iso(d) }
        return iso(d)
    }
    function blank() { const x = free(null); return {text: "", photo: "", photo_u: "", buttons: [], preview: false, silent: false, pin: true, unpin: 1, del: 24, target: "main", mode: "later", date: x.slice(0, 10), time: x.slice(11), client: "", price: "", paid: false, note: ""} }
    function load() {
        const a = cur, id = a ? a.id : "new"
        if (fid === id) return
        fid = id; dirty = false; chk = null; link = null; ask = ""; spoil = false
        if (!a) { const n = Object.assign(blank(), s.draft || {}); if (!n.date || new Date(n.date + "T" + (n.time || "12:00")) < new Date()) { const x = free(null); n.date = x.slice(0, 10); n.time = x.slice(11) } f = n }
        else if (["scheduled", "error", "missed"].includes(a.status)) { const x = a.when && new Date(a.when) > new Date() ? a.when : free(null, a.id)
            f = {text: a.source, photo: a.photo, photo_u: a.photo_u, buttons: a.buttons.map(b => Object.assign({}, b)), preview: a.preview, silent: a.silent, pin: a.pin, unpin: a.unpin, del: a.del, target: a.target, mode: "later", date: x.slice(0, 10), time: x.slice(11), client: a.client, price: a.price, paid: a.paid, note: a.note} }
        else { f = null; if (s.tg_ok && a.link) App.call("as", {op: "views", id: a.id}, r => { if (r.items) { s = r; fill() } }) }
        custom = !!f && !pre
        if (f) { txt.text = f.text; txt.input.cursorPosition = 0 }
        formLoaded()
        check()
    }
    function put(x) { f = Object.assign({}, f, x); touch() }
    function touch() { dirty = true; if (sel === "new") save.restart(); soon.restart() }
    function check() { const id = fid, form = f || (cur ? {text: cur.source, photo: cur.photo, buttons: cur.buttons} : null); if (form) App.call("as", {op: "check", form: form}, r => { if (r.ok && id === fid) chk = r }) }
    function choose(id) {
        if (id === sel) return
        if (dirty && sel !== "new") { App.toast("Зміни не збережено. Збережи або скасуй їх", "warn"); return }
        flush(); sel = id; fid = ""; load(); edit.contentY = 0
    }
    function flush() { if (sel === "new" && f && save.running) { save.stop(); App.call("as", {op: "draft", form: f}) } }
    function photo(x) { App.call("as", Object.assign({op: "photo"}, x), r => { if (r.ok && f) put({photo: r.path, photo_u: r.u, preview: false}) }) }
    function send(op) { save.stop(); ask = ""; if (op === "publish") dirty = false; act(op, {id: cur ? cur.id : null, form: f}) }
    function human(v) { if (!v) return ""; const d = new Date(v), a = new Date(), z = new Date(v); a.setHours(0, 0, 0, 0); z.setHours(0, 0, 0, 0); const k = Math.round((z - a) / 864e5); return (k === 0 ? "сьогодні" : k === 1 ? "завтра" : k === -1 ? "вчора" : App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1)) + " о " + v.slice(11, 16) }
    function money(n) { return App.num(n) + " грн" }
    function short(a) { const p = s.presets.find(x => x[2] === a.pin && (!x[2] || x[3] === a.unpin) && x[4] === a.del); return p ? (p[0] === "plain" ? "" : p[1]) : (a.pin ? "закріп " + (a.unpin || "∞") : "") + (a.del ? " / " + a.del : "") }
    function fill() {
        const q = find.toLowerCase(), it = s.items.filter(a => !q || (a.title + " " + a.source + " " + a.client + " " + a.note).toLowerCase().includes(q)), out = [], g = k => it.filter(a => a.group === k)
        const day = v => { const h = human(v).split(" о ")[0]; return h.charAt(0).toUpperCase() + h.slice(1) }
        if (flt === "trash") s.trash.forEach(t => out.push({t: t}))
        else {
            if (flt === "all" || flt === "up") { out.push({n: true}); const at = g("att"); if (at.length) out.push({day: "Не вийшли", bad: true}); at.forEach(a => out.push({a: a}))
                let p = ""; g("up").sort((a, b) => a.when.localeCompare(b.when)).forEach(a => { if (a.when.slice(0, 10) !== p) { p = a.when.slice(0, 10); out.push({day: day(a.when)}) } out.push({a: a}) }) }
            if (flt === "all" || flt === "live") { const l = g("live").sort((a, b) => b.sent_at.localeCompare(a.sent_at)); if (l.length) out.push({day: "Зараз у каналі"}); l.forEach(a => out.push({a: a})) }
            if (flt === "all" || flt === "arch") { const l = g("archive").sort((a, b) => b.sent_at.localeCompare(a.sent_at)); if (l.length) out.push({day: "Архів"}); l.slice(0, flt === "arch" ? 400 : 30).forEach(a => out.push({a: a})) } }
        rows = out
    }
    onFltChanged: { App.setPref("a_flt", flt); if (s) fill() }
    onFindChanged: if (s) fill()
    Component.onCompleted: act("state")
    Component.onDestruction: flush()
    function pollNow(){
        if(!App.visualActive)return

        if(!s || !s.job){act("state");return}
        App.call("as",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
            else act("state")
        })
    }
    Timer { id:poll; interval:30000; onTriggered:w.pollNow() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive && w.s)w.pollNow();else poll.stop()} }
    Timer { id: soon; interval: 250; onTriggered: w.check() }
    Timer { id: save; interval: 600; onTriggered: App.call("as", {op: "draft", form: w.f}) }
    Connections { target: backend; function onFilesPicked(json) { w.photo({paths: JSON.parse(json)}) } }
    DropArea { anchors.fill: parent; onEntered: e => { if (!e.hasUrls || !w.f) e.accepted = false } onDropped: e => { w.photo({urls: e.urls.map(String)}); e.accept(Qt.CopyAction) } }

    Head {
        x: 34; y: 26; width: parent.width - 68; title: "Реклама"
        sub: { if (!w.s) return ""; const m = w.s.money, n = w.s.items.filter(a => a.group === "up").length, l = w.s.items.filter(a => a.group === "live").length
            return "Заплановано " + n + " · у каналі " + l + " · цього місяця " + w.money(m.month) + (m.month ? ", оплачено " + w.money(m.paid) : "") + (m.debt ? " · ще не оплатили " + w.money(m.debt) : "") }
        Btn { icon: "plus"; text: "Нова реклама"; kind: "acc"; implicitHeight: 36; onClicked: { if (w.flt === "trash") w.flt = "all"; w.choose("new") } }
    }
    Strip { id: st; x: 34; y: 108; width: parent.width - 68; m: !w.s ? null : !w.s.job && w.s.msg ? w.s.msg : !w.s.configured && !hush ? {kind: "warn", text: w.s.problem + ". Скласти й запланувати можна вже зараз, публікація запрацює після налаштування бота."} : null; property bool hush: false; onSeen: { if (w.s.msg) { App.call("as", {op: "seen"}); w.s = Object.assign({}, w.s, {msg: null}) } else hush = true } }

    Item {
        id: win
        visible: !!w.s; x: 34; y: st.visible ? st.y + st.height + 12 : 108; width: parent.width - 68; height: parent.height - y - 26
        Card { anchors.fill: parent; radius: Theme.r(16); }

        // ---------------- список ----------------
        Item {
            id: left
            width: Math.max(250, Math.min(330, win.width * .27)); height: parent.height
            Field { x: 12; y: 12; width: parent.width - 58; icon: "search"; hint: "Текст чи замовник"; onEdited: t => w.find = t }
            Drop { anchors { right: parent.right; rightMargin: 10 } y: 12; plain: true; icon: "list"; tip: "Що показувати"; menuWidth: 210; value: w.flt; items: [{k: "all", t: "Усі"}, {k: "up", t: "Заплановані"}, {k: "live", t: "Зараз у каналі"}, {k: "arch", t: "Архів"}, {k: "trash", t: "Кошик", sub: w.s && w.s.trash.length ? String(w.s.trash.length) : ""}]; onPicked: k => w.flt = k }
            Rectangle { y: 55; width: parent.width; height: 1; color: Theme.line }
            ListView {
                id: list
                x: 6; y: 60; width: parent.width - 10; height: parent.height - 66; clip: true; model: w.rows; boundsBehavior: Flickable.StopAtBounds
                delegate: Item { id: r; required property var modelData; readonly property var a: modelData.a || null; readonly property bool on: a ? a.id === w.sel : !!modelData.n && w.sel === "new"
                    width: list.width - 8; height: modelData.day ? 34 : 62
                    Txt { visible: !!r.modelData.day; x: 10; height: 34; topPadding: 6; text: (r.modelData.day || "").toUpperCase(); font.pixelSize: 11; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: r.modelData.bad ? Theme.badInk : Theme.muted }
                    Rectangle { visible: !r.modelData.day; width: parent.width; height: 60; radius: Theme.r(11); color: r.on ? Theme.mix(Theme.card, Theme.accent, Theme.selK) : rh.hovered && !r.modelData.t ? Theme.a(Theme.text, .05) : "transparent"
                        HoverHandler { id: rh; cursorShape: r.modelData.t ? Qt.ArrowCursor : Qt.PointingHandCursor } TapHandler { enabled: !r.modelData.t; onTapped: w.choose(r.a ? r.a.id : "new") }
                        Rectangle { visible: r.on; width: 3; height: 38; radius: Theme.r(2); anchors.verticalCenter: parent.verticalCenter; color: Theme.meter }
                        Rectangle { x: 9; y: 8; width: 44; height: 44; radius: Theme.r(9); color: r.modelData.n ? Theme.a(Theme.accent, .2) : Theme.box; Icon { anchors.centerIn: parent; visible: !ph.ready; name: r.modelData.n ? "plus" : r.modelData.t ? "trash" : "ads"; size: 19; color: r.modelData.n ? Theme.link : Theme.faint } RoundImg { id: ph; anchors.fill: parent; radius: Theme.r(9); source: r.a ? r.a.photo_u : "" } }
                        Column { x: 63; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 63 - rt.width - 14; spacing: 2
                            readonly property string dr: (w.sel === "new" && w.f ? w.f.text : ((w.s || {}).draft || {}).text || "").trim()
                            Txt { width: parent.width; text: r.a ? App.clean(r.a.title) : r.modelData.t ? App.clean(r.modelData.t.label) : parent.dr ? "Чернетка" : "Нова реклама"; font.weight: 600; font.pixelSize: 13 }
                            Txt { width: parent.width; font.pixelSize: 12; color: Theme.muted; text: r.a ? [r.a.client, r.a.price ? r.a.price.replace(/\s*грн$/i, "") + " грн" : ""].filter(x => x).join(" · ") || w.short(r.a) || "без замовника" : r.modelData.t ? "ще " + r.modelData.t.days + " дн." : App.clean(parent.dr.split("\n")[0].replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/[*_~|+`]/g, "")) || "склади пост і обери час" } }
                        Column { id: rt; visible: !!r.a; anchors { right: parent.right; rightMargin: 9; verticalCenter: parent.verticalCenter } spacing: 4
                            Txt { anchors.right: parent.right; font.pixelSize: 12; font.weight: 600; text: !r.a ? "" : r.a.status === "scheduled" ? r.a.when.slice(11, 16) : r.a.status === "sent" ? r.a.sent_at.slice(8, 10) + "." + r.a.sent_at.slice(5, 7) : w.stt[r.a.status]; color: !r.a ? Theme.muted : r.a.status === "scheduled" ? Theme.link : r.a.group === "live" ? Theme.goodInk : r.a.status === "sent" ? Theme.muted : Theme.badInk }
                            Row { anchors.right: parent.right; spacing: 4; Tag { visible: !!r.a && r.a.target === "test"; text: "тест"; ink: Theme.warnInk } Tag { visible: !!r.a && !!r.a.price && !r.a.paid; text: "борг"; ink: Theme.warnInk } Tag { visible: !!r.a && r.a.status !== "sent" && !!w.short(r.a); text: r.a ? w.short(r.a) : ""; ink: Theme.link } } }
                        Btn { visible: !!r.modelData.t; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } icon: "undo"; tip: "Відновити"; onClicked: w.act("restore", {slot: r.modelData.t.slot}) } } }
            }
            Bar { view: list; visible: list.visibleArea.heightRatio < .999 }
            Txt { visible: !w.rows.length; anchors.centerIn: list; color: Theme.muted; text: w.flt === "trash" ? "Кошик порожній" : "Тут поки порожньо" }
            Rectangle { x: parent.width; width: 1; height: parent.height; color: Theme.line }
        }

        // ---------------- редактор ----------------
        Flickable {
            id: edit
            x: left.width + 1; width: win.width - x - (w.wide ? pv.width : 0); height: parent.height - (foot.visible ? foot.height : 0); clip: true; contentHeight: ec.height + 36; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: ec
                x: 20; y: 14; width: edit.width - 40; spacing: 12
                Item { width: parent.width; height: 34
                    Txt { id: hd; height: 34; text: !w.cur ? "Нова реклама" : w.f ? "Реклама " + (w.cur.when ? "на " + w.human(w.cur.when) : "") : w.cur.group === "live" ? "Зараз у каналі" : "Вийшла " + w.human(w.cur.sent_at); font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                    Tag { visible: !!w.cur && !!w.f && w.ask === ""; x: hd.width + 12; y: 8; text: w.cur ? w.stt[w.cur.status] || "" : ""; ink: w.cur && w.cur.status === "scheduled" ? Theme.link : Theme.badInk }
                    Btn { visible: !!w.cur && w.ask !== "del"; anchors.right: parent.right; icon: "trash"; kind: "red"; tip: w.f ? "У кошик, вона не вийде" : "Прибрати запис зі списку. Пост у каналі лишиться"; onClicked: w.ask = "del" }
                    Row { visible: w.ask === "del"; anchors.right: parent.right; spacing: 7; Txt { height: 34; text: w.f ? "У кошик? Вона не вийде" : "Прибрати лише запис?"; font.pixelSize: 13; font.weight: 500 } Btn { text: "Так"; kind: "redfill"; onClicked: { w.ask = ""; w.dirty = false; w.act("remove", {id: w.sel}) } } Btn { text: "Ні"; kind: "ghost"; onClicked: w.ask = "" } } }
                Strip { button: ""; m: w.cur && w.f && w.cur.error ? {kind: "error", text: "Чому не вийшла: " + w.cur.error + (w.cur.retry_at ? ". Спробую ще раз о " + w.cur.retry_at.slice(11, 16) : "")} : w.cur && !w.f && w.cur.warning ? {kind: "warn", text: w.cur.warning} : null }

                // --- уже вийшла ---
                Box { visible: !!w.cur && !w.f; icon: "eye"; title: "У каналі"
                    readonly property var a: w.cur || {views: 0, sent_at: ""}
                    id: live
                    Row { spacing: 28; Column { Txt { text: live.a.views ? App.num(live.a.views) : "—"; font.pixelSize: Theme.px(37, 32); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws} Txt { text: "переглядів"; font.pixelSize: 12; color: Theme.muted } }
                        Column { spacing: 5; anchors.verticalCenter: parent.verticalCenter; Repeater { model: [live.a.sent_at ? "Опубліковано " + w.human(live.a.sent_at) + " у " + live.a.tname : "", live.a.pinned ? "Закріплено, " + (live.a.unpin_at ? "відкріпиться " + w.human(live.a.unpin_at) : "без строку") : "", live.a.delete_at && !live.a.deleted_at ? "Зникне з каналу " + w.human(live.a.delete_at) : "", live.a.deleted_at ? "Прибрано з каналу " + w.human(live.a.deleted_at) : ""].filter(x => x); Txt { required property string modelData; text: modelData; font.pixelSize: 13; color: Theme.text2 } } } }
                    Flow { visible: w.ask !== "chan"; width: parent.width; spacing: 7; topPadding: 4
                        Btn { icon: "repeat"; kind: "acc"; text: "Повторити"; tip: "Скопіювати текст, картинку й кнопки в нову рекламу"; onClicked: App.call("as", {op: "clone", id: w.sel}, r => { if (!r.ok || !r.form) return; const x = w.free(null); w.sel = "new"; w.fid = "new"; w.f = Object.assign(w.blank(), r.form, {date: x.slice(0, 10), time: x.slice(11)}); w.custom = !w.pre; txt.text = w.f.text; w.formLoaded(); w.dirty = false; App.call("as", {op: "draft", form: w.f}); w.check(); w.fill(); App.toast("Скопійовано в нову рекламу, обери час", "") }) }
                        Btn { visible: !!live.a.link; icon: "send"; text: "Відкрити в Telegram"; onClicked: backend.web(live.a.link) }
                        Btn { visible: !!live.a.pinned; icon: "pin"; text: "Відкріпити"; onClicked: w.act("unpin", {id: w.sel}) }
                        Btn { visible: !!live.a.can_delete; kind: "red"; text: "Прибрати з каналу"; tip: "Бот може це лише 48 годин після публікації"; onClicked: w.ask = "chan" } }
                    Row { visible: w.ask === "chan"; spacing: 7; topPadding: 4; Txt { height: 32; text: "Прибрати пост із каналу?"; font.pixelSize: 13; font.weight: 500 } Btn { text: "Так"; kind: "redfill"; onClicked: { w.ask = ""; w.act("chandel", {id: w.sel}) } } Btn { text: "Ні"; kind: "ghost"; onClicked: w.ask = "" } } }

                // --- текст ---
                Box { id: tb; visible: !!w.f; icon: "pen"; title: "Текст"
                    Txt { parent: tb; anchors { right: parent.right; rightMargin: 14 } y: 11; text: w.chk ? w.chk.length + " із " + w.chk.limit : ""; font.pixelSize: 12; color: w.chk && w.chk.length > w.chk.limit ? Theme.badInk : Theme.muted }
                    Flow { width: parent.width; spacing: 5
                        component T: Btn { pad: 9; implicitHeight: 30; implicitWidth: Math.max(32, tw.implicitWidth + 18); property string t; property alias f: tw.font; Txt { id: tw; anchors.centerIn: parent; text: parent.t; font.pixelSize: 13; font.weight: 600 } }
                        Drop { height: 30; icon: "list"; text: "Шаблон"; menuWidth: 220; items: w.s ? w.s.templates.map((t, i) => ({k: i, t: App.clean(t[0])})) : []; onPicked: k => { const t = w.s.templates[k][1]; txt.text = txt.text.trim() ? txt.text.replace(/\s+$/, "") + "\n\n" + t : t; w.put({text: txt.text}) } }
                        T { t: "Ж"; f.weight: 800; tip: "Жирний (Ctrl+B)"; onClicked: txt.wrap("**") } T { t: "К"; f.italic: true; tip: "Курсив (Ctrl+I)"; onClicked: txt.wrap("__") } T { t: "П"; f.underline: true; tip: "Підкреслений (Ctrl+U)"; onClicked: txt.wrap("++") } T { t: "З"; f.strikeout: true; tip: "Закреслений"; onClicked: txt.wrap("~~") }
                        T { t: "Спойлер"; tip: "Ховається, розкривається по кліку"; onClicked: txt.wrap("||") } T { t: "Код"; tip: "Копіюється одним дотиком, зручно для промокоду"; onClicked: txt.wrap("`") } T { t: "Цитата"; onClicked: txt.quote() }
                        Btn { icon: "link"; implicitHeight: 30; text: "Посилання"; tip: "Зробити виділене посиланням (Ctrl+K)"; onClicked: tb.start() } }
                    function start() { let a = txt.input.selectionStart, b = txt.input.selectionEnd; const v = txt.text; while (a < b && /\s/.test(v[a])) a++; while (b > a && /\s/.test(v[b - 1])) b--; if (a === b) { App.toast("Виділи слово чи фразу, яка стане посиланням", ""); return } w.link = [a, b]; url.text = ""; url.input.forceActiveFocus() }
                    function done() { const u = url.text.trim(); if (!u || !w.link) return; const v = txt.text, n = "[" + v.slice(w.link[0], w.link[1]) + "](" + u + ")", a = w.link[0]; txt.input.remove(w.link[0], w.link[1]); txt.input.insert(a, n); w.link = null; w.put({text: txt.text}); txt.input.forceActiveFocus() }
                    Rectangle { visible: !!w.link; width: parent.width; height: 44; radius: Theme.r(10); color: Theme.a(Theme.accent, .15); Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "link"; size: 16; color: Theme.link } Txt { id: lt; x: 36; height: 44; width: Math.min(implicitWidth, 150); text: w.link ? "«" + txt.text.slice(w.link[0], w.link[1]) + "»" : ""; font.pixelSize: 13; font.weight: 600 }
                        Field { id: url; x: lt.x + lt.width + 10; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 122; hint: "@канал або https://сайт"; onAccepted: tb.done() } Row { anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } spacing: 2; Btn { text: "Готово"; kind: "acc"; onClicked: tb.done() } Btn { icon: "close"; kind: "ghost"; onClicked: w.link = null } } }
                    Area { id: txt; least: 130; most: 300; hint: "Встав текст від замовника. Виділи слово, і кнопки вгорі зроблять його жирним чи посиланням."; onEdited: t => { if (w.f && t !== w.f.text) w.put({text: t}) }
                        onKey: e => { const m = ({[Qt.Key_B]: "**", [Qt.Key_I]: "__", [Qt.Key_U]: "++"})[e.key]; if (m) { txt.wrap(m); e.accepted = true } else if (e.key === Qt.Key_K) { tb.start(); e.accepted = true } else if (e.key === Qt.Key_V) { const p = backend.clipPhoto(); if (p) { w.photo({paths: [p]}); e.accepted = true } } } }
                    Repeater { model: w.f && w.chk && (w.f.text.trim() || w.f.photo) ? w.chk.errors.map(x => ({t: x, bad: true})).concat(w.chk.warnings.map(x => ({t: x}))) : []; Row { required property var modelData; spacing: 8; Icon { name: "alert"; size: 15; y: 1; color: modelData.bad ? Theme.badInk : Theme.warnInk } Txt { width: tb.width - 56; text: modelData.t; font.pixelSize: 13; color: modelData.bad ? Theme.badInk : Theme.warnInk; wrapMode: Text.Wrap; elide: Text.ElideNone } } }
                    Flow { width: parent.width; spacing: 6; Repeater { model: w.chk ? w.chk.links : []; Rectangle { required property var modelData; width: Math.min(ec.width - 30, lx.implicitWidth + 22); height: 26; radius: Theme.r(8); color: Theme.a(modelData.ok ? Theme.accent : Theme.bad, .16); Txt { id: lx; x: 11; width: parent.width - 22; height: 26; text: modelData.label + " → " + (modelData.ok ? modelData.url : "неправильна адреса"); font.pixelSize: 12; color: modelData.ok ? Theme.text2 : Theme.badInk } } } } }

                // --- картинка й кнопки ---
                Box { visible: !!w.f; icon: "image"; title: "Картинка і кнопки"
                    Row { spacing: 12
                        Rectangle { width: w.f && w.f.photo_u ? 120 : 210; height: 76; radius: Theme.r(11); color: Theme.field; border.color: ih.hovered ? Theme.accent : Theme.line; HoverHandler { id: ih; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: backend.pickFiles("image") }
                            RoundImg { anchors.fill: parent; radius: Theme.r(11); source: w.f ? w.f.photo_u : "" } Column { visible: !(w.f && w.f.photo_u); anchors.centerIn: parent; spacing: 4; Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "image"; size: 20; color: Theme.muted } Txt { text: "Перетягни, встав або обери"; font.pixelSize: 12; color: Theme.muted } } }
                        Column { visible: !!w.f && !!w.f.photo_u; anchors.verticalCenter: parent.verticalCenter; spacing: 6; Row { spacing: 6; Btn { text: "Замінити"; onClicked: backend.pickFiles("image") } Btn { text: "Прибрати"; kind: "red"; onClicked: w.put({photo: "", photo_u: ""}) } } Txt { text: "З картинкою текст до " + (w.s ? w.s.caption_limit : 1024) + " символів"; font.pixelSize: 12; color: Theme.muted } } }
                    Repeater { model: w.f ? w.f.buttons.length : 0
                        Row { id: br; required property int index; spacing: 7; width: parent.width; function upd(x) { w.f.buttons = w.f.buttons.map((b, i) => i === index ? Object.assign({}, b, x) : b); w.touch() }
                            Field { width: (parent.width - 50) * .42; hint: "Напис"; onEdited: t => br.upd({text: t}); Component.onCompleted: text = w.f.buttons[br.index].text } Field { width: (parent.width - 50) * .58; hint: "@канал або https://…"; onEdited: t => br.upd({url: t}); Component.onCompleted: text = w.f.buttons[br.index].url }
                            Btn { icon: "close"; kind: "ghost"; tip: "Прибрати кнопку"; onClicked: { const l = w.f.buttons.filter((x, i) => i !== br.index); w.put({buttons: []}); w.put({buttons: l}) } } } }
                    Btn { visible: !!w.f && w.f.buttons.length < 3; icon: "plus"; text: "Кнопка під постом"; onClicked: w.put({buttons: w.f.buttons.concat([{text: w.f.buttons.length ? "" : "Підписатися", url: ""}])}) } }

                // --- формат ---
                Box { visible: !!w.f; icon: "pin"; title: "Формат розміщення"
                    Flow { width: parent.width; spacing: 6; Repeater { model: w.s ? w.s.presets : []; Pick { required property var modelData; text: modelData[1]; on: !w.custom && !!w.pre && w.pre[0] === modelData[0]; onClicked: { w.custom = false; w.put({pin: modelData[2], unpin: modelData[3], del: modelData[4]}) } } } Pick { text: "Своє"; on: w.custom || !w.pre; onClicked: w.custom = true } }
                    Flow { visible: w.custom || !w.pre; width: parent.width; spacing: 10
                        Sw { on: !!w.f && !!w.f.pin; text: "Закріпити"; onToggled: v => w.put({pin: v}) }
                        Drop { visible: !!w.f && !!w.f.pin; value: w.f ? +w.f.unpin : 0; items: w.s ? w.s.unpin_h.map(h => ({k: h, t: h ? "на " + h + " год" : "без строку"})) : []; onPicked: k => w.put({unpin: k}) }
                        Drop { value: w.f ? +w.f.del : 0; items: w.s ? w.s.del_h.map(h => ({k: h, t: h ? "прибрати через " + h + " год" : "не прибирати"})) : []; tip: "Бот може прибрати пост лише протягом 48 годин"; onPicked: k => w.put({del: k}) } }
                    Txt { width: parent.width; font.pixelSize: 13; color: Theme.muted; text: !w.f ? "" : (w.f.pin ? w.f.unpin ? "Закріпиться на " + w.f.unpin + " год" : "Закріпиться без строку" : "Без закріплення") + ", " + (w.f.del ? "зникне з каналу через " + w.f.del + " год" : "лишиться в каналі") }
                    Flow { width: parent.width; spacing: 16; Sw { on: !!w.f && !!w.f.silent; text: "Без звуку"; onToggled: v => w.put({silent: v}) } Sw { visible: !!w.f && !w.f.photo; on: !!w.f && !!w.f.preview; text: "Прев'ю посилання"; onToggled: v => w.put({preview: v}) } } }

                // --- коли ---
                Box { id: wb; visible: !!w.f; icon: "calendar"; title: "Куди й коли"
                    readonly property string me: w.f && w.f.date && w.f.time ? w.f.date + "T" + w.f.time : ""
                    readonly property var busy: w.s && w.f ? w.s.busy.filter(b => b.dt.slice(0, 10) === w.f.date && b.id !== w.sel) : []
                    readonly property var close: me ? busy.filter(b => Math.abs(new Date(b.dt) - new Date(me)) < w.near * 6e4) : []
                    Flow { width: parent.width; spacing: 9
                        Seg { visible: !!w.s && w.s.test; value: w.f ? w.f.target : "main"; items: w.s ? [{k: "main", t: w.s.names.main}, {k: "test", t: "Тестовий"}] : []; onPicked: k => w.put({target: k}) }
                        Seg { value: w.f ? w.f.mode : "later"; items: [{k: "later", t: "У певний час"}, {k: "now", t: "Зараз"}]; onPicked: k => { w.ask = ""; w.put({mode: k}) } }
                        DatePick { visible: !!w.f && w.f.mode === "later"; value: wb.me; onPicked: v => w.put({date: v.slice(0, 10), time: v.slice(11, 16)}) }
                        Btn { visible: !!w.f && w.f.mode === "later"; icon: "bolt"; implicitHeight: 34; text: "Вільне вікно"; tip: "Найближчий час, коли за пів години поруч немає інших постів"; onClicked: { const x = w.free(wb.me || null, w.sel); w.put({date: x.slice(0, 10), time: x.slice(11)}) } } }
                    Item { visible: !!w.f && w.f.mode === "later"; width: parent.width; height: 36; id: ax; function at(v) { const d = new Date(v); return (d.getHours() * 60 + d.getMinutes()) / 1440 * width }
                        Rectangle { y: 8; width: parent.width; height: 6; radius: Theme.r(3); color: Theme.box } Rectangle { visible: !!wb.me; x: Math.max(0, ax.at(wb.me) - w.near / 1440 * ax.width); y: 3; width: 2 * w.near / 1440 * ax.width; height: 16; radius: Theme.r(5); color: Theme.a(wb.close.length ? Theme.bad : Theme.good, .25) }
                        Repeater { model: 9; Txt { required property int index; x: Math.max(0, Math.min(ax.width - width, ax.width * index / 8 - width / 2)); y: 20; text: App.p2(index * 3); font.pixelSize: 11; color: Theme.faint } }
                        Repeater { model: wb.busy; Rectangle { required property var modelData; x: ax.at(modelData.dt) - 5; y: 6; width: 10; height: 10; radius: Theme.r(5); color: modelData.kind === "ad" ? Theme.warn : modelData.kind === "tg" ? Theme.tg : Theme.accent; HoverHandler { id: bh } Tip { shown: bh.hovered; text: modelData.dt.slice(11, 16) + " · " + App.clean(modelData.label) } } }
                        Rectangle { visible: !!wb.me; x: ax.at(wb.me) - 1.5; y: 1; width: 3; height: 20; radius: Theme.r(2); color: Theme.text } }
                    Txt { visible: !!w.f; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: w.past ? Theme.warnInk : Theme.muted; text: !w.f ? "" : w.f.mode === "now" ? "Вийде одразу після підтвердження" : w.past ? "Цей час уже минув" : "Вийде " + w.human(wb.me) + (wb.close.length ? "" : ". Поруч інших постів немає") }
                    Repeater { model: w.f && w.f.mode === "later" && !w.past ? wb.close : []; Txt { required property var modelData; readonly property int m: Math.round((new Date(modelData.dt) - new Date(wb.me)) / 6e4); width: wb.width - 28; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.warnInk; text: (m ? "За " + Math.abs(m) + " хв " + (m > 0 ? "після неї" : "до неї") : "У той самий час") + " вийде " + App.clean(modelData.label) + ". Реклама загубиться між постами." } } }

                // --- замовлення ---
                Box { id: ob; icon: "user"; title: "Замовлення, у канал не йде"
                    Component.onCompleted: pull()
                    Connections { target: w; function onFormLoaded() { ob.pull() } }
                    function pull() { const a = w.f || w.cur || {}; c1.text = a.client || ""; c2.text = a.price || ""; c3.text = a.note || ""; paid = !!a.paid }
                    property bool paid: false
                    function put(x) { if (w.f) w.put(x) }
                    Row { width: parent.width; spacing: 8; Field { id: c1; width: parent.width - 270; hint: "Замовник (@нік, назва)"; onEdited: t => ob.put({client: t}) } Field { id: c2; width: 120; hint: "Ціна, грн"; onEdited: t => ob.put({price: t}) } Sw { height: 32; on: ob.paid; text: "Оплачено"; onToggled: v => { ob.paid = v; ob.put({paid: v}) } } }
                    Row { width: parent.width; spacing: 8; Field { id: c3; width: parent.width - (w.f ? 0 : 108); hint: "Нотатка: умови, контакт, що обіцяли"; onEdited: t => ob.put({note: t}) } Btn { visible: !w.f; text: "Зберегти"; kind: "acc"; onClicked: { w.act("meta", {id: w.sel, client: c1.text, price: c2.text, note: c3.text, paid: ob.paid}); App.toast("Збережено", "") } } } }
                Loader { active: !w.wide; visible: active; width: parent.width; height: active ? 460 : 0; sourceComponent: prev }
            }
        }
        Bar { view: edit; visible: edit.visibleArea.heightRatio < .999 }

        // ---------------- низ редактора ----------------
        Item { id: foot; visible: !!w.f; x: edit.x; y: parent.height - height; width: edit.width; height: 62
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Row { visible: w.ask !== "pub"; x: 20; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                Btn { implicitHeight: 38; pad: 18; kind: "acc"; enabled: !w.why && !(w.cur && !w.dirty && w.cur.status === "scheduled" && w.f && w.f.mode === "later"); text: !w.f ? "" : w.f.mode === "now" ? "Опублікувати зараз" : !w.cur ? "Запланувати" : w.cur.status === "scheduled" ? "Зберегти зміни" : "Запланувати знову"; onClicked: if (w.f.mode === "now") w.ask = "pub"; else w.send("save") }
                Btn { visible: !!w.cur && w.dirty; implicitHeight: 38; kind: "ghost"; text: "Скасувати зміни"; onClicked: { w.fid = ""; w.load() } }
                Btn { id: wipe; property bool sure: false; visible: !w.cur && !!w.f && !!(w.f.text || w.f.photo || w.f.client); implicitHeight: 38; kind: sure ? "redfill" : "ghost"; text: sure ? "Очистити? Натисни ще раз" : "Очистити"; onClicked: { if (sure) { sure = false; w.f = w.blank(); txt.text = ""; w.dirty = false; w.chk = null; w.custom = false; w.formLoaded(); App.call("as", {op: "draft", form: w.f}); w.check(); w.fill() } else { sure = true; ct.restart() } } Timer { id: ct; interval: 4000; onTriggered: wipe.sure = false } }
                Txt { height: 38; width: Math.max(0, foot.width - x - 40); text: w.why; font.pixelSize: 13; color: Theme.muted } }
            Row { visible: w.ask === "pub"; x: 20; anchors.verticalCenter: parent.verticalCenter; spacing: 9; Txt { height: 38; text: "Опублікувати в " + (w.s && w.f ? w.s.names[w.f.target] : "") + " просто зараз?"; font.weight: 500 } Btn { implicitHeight: 34; anchors.verticalCenter: parent.verticalCenter; text: "Так"; kind: "acc"; onClicked: w.send("publish") } Btn { implicitHeight: 34; anchors.verticalCenter: parent.verticalCenter; text: "Ні"; kind: "ghost"; onClicked: w.ask = "" } } }

        // ---------------- перегляд ----------------
        Item { id: pv; visible: w.wide; anchors.right: parent.right; width: 340; height: parent.height; Rectangle { width: 1; height: parent.height; color: Theme.line } Loader { anchors { fill: parent; leftMargin: 1; topMargin: 1; rightMargin: 1; bottomMargin: 1 } active: w.wide; sourceComponent: prev } }
        Component { id: prev
            Rectangle { id: tg; radius: Theme.r(15); color: Theme.dark ? "#0e1621" : "#dfe8f1"
                readonly property var d: w.f || (w.cur ? {photo_u: w.cur.photo_u, preview: w.cur.preview, target: w.cur.target, time: (w.cur.sent_at || w.cur.when).slice(11, 16)} : {})
                readonly property string name: w.s ? w.s.names[d.target || "main"] : ""
                Rectangle { width: parent.width; height: 58; radius: Theme.r(15); color: Theme.dark ? "#17212b" : "#ffffff"; Rectangle { y: 30; width: parent.width; height: 28; color: parent.color }
                    Rectangle { x: 14; y: 11; width: 36; height: 36; radius: Theme.r(18); color: Theme.accent; Txt { visible: !App.info.logo; anchors.centerIn: parent; text: App.info.name.charAt(0).toUpperCase(); color: "#fff"; font.weight: 700 } RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: Theme.r(18); source: App.info.logo } }
                    Txt { x: 60; y: 10; width: parent.width - 74; text: App.info.name; font.weight: 600 } Txt { x: 60; y: 30; width: parent.width - 74; text: tg.name + " · так побачать підписники"; font.pixelSize: 12; color: Theme.muted } }
                Flickable { id: ch; y: 58; width: parent.width; height: parent.height - 58; clip: true; contentHeight: bb.height + 30; boundsBehavior: Flickable.StopAtBounds
                    Column { id: bb; x: 12; y: 14; width: ch.width - 24; spacing: 4
                        Rectangle { width: parent.width; height: bi.height + 12; radius: Theme.r(14); color: Theme.dark ? "#182533" : "#fff"
                            Column { id: bi; width: parent.width
                                RoundImg { id: im; visible: !!tg.d.photo_u; width: parent.width; height: visible && ready ? Math.min(380, width * Math.min(1.35, ratio)) : visible ? 180 : 0; radius: Theme.r(14); source: tg.d.photo_u || "" }
                                Text { visible: !!text; x: 13; width: parent.width - 26; topPadding: 10; textFormat: Text.RichText; wrapMode: Text.Wrap; color: Theme.text; font.family: Theme.font; font.pixelSize: 14; lineHeight: 1.18
                                    text: { if (!w.chk || !w.chk.body.trim()) return tg.d.photo_u ? "" : "<span style='color:#6d7f8f'>Тут з'явиться рекламний пост</span>"; const c = Theme.dark ? "#6ab3f3" : "#168acd", g = Theme.dark ? "#3a4a5a" : "#b9c6d2"
                                        return w.chk.body.replace(/<a href="([^"]*)" data-url="[^"]*">/g, `<a href="$1" style="color:${c};text-decoration:none">`).replace(/<span class="sp"[^>]*>/g, w.spoil ? `<span style="background-color:${g}">` : `<span style="background-color:${g};color:${g}">`).replace(/<blockquote>/g, `<table cellpadding="6" width="100%" style="margin:4px 0"><tr><td style="background-color:${Theme.dark ? "#213246" : "#e8f1f9"}">`).replace(/<\/blockquote>/g, "</td></tr></table>") }
                                    onLinkActivated: u => backend.web(u); HoverHandler { cursorShape: parent.hoveredLink ? Qt.PointingHandCursor : Qt.ArrowCursor } TapHandler { onTapped: w.spoil = !w.spoil } }
                                Txt { x: 13; width: parent.width - 26; topPadding: 6; horizontalAlignment: Text.AlignRight; text: !w.f ? tg.d.time || "" : w.f.mode === "now" ? "зараз" : w.f.time; font.pixelSize: 11; color: "#6d7f8f" } } }
                        Row { id: ib; visible: !!w.chk && w.chk.buttons.length > 0; width: parent.width; spacing: 4; Repeater { model: w.chk ? w.chk.buttons : []; Rectangle { required property var modelData; width: (ib.width - 4 * (w.chk.buttons.length - 1)) / w.chk.buttons.length; height: 36; radius: Theme.r(9); color: Theme.dark ? "#22364a" : Theme.a("#5d7f9e", .55); Txt { anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 12); text: modelData.text; color: "#fff"; font.pixelSize: 13; font.weight: 500 } HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: backend.web(modelData.url) } } } }
                        Txt { width: parent.width; topPadding: 8; text: "Посилання й кнопки тут працюють: перевір, куди вони ведуть"; font.pixelSize: 12; color: "#6d7f8f"; wrapMode: Text.Wrap; elide: Text.ElideNone; horizontalAlignment: Text.AlignHCenter } } }
            }
        }
        Busy { anchors.fill: parent; radius: Theme.r(16); job: w.s ? w.s.job : null }
    }
    Spin { anchors.centerIn: parent; visible: !w.s }
}
