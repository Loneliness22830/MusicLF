import QtQuick
import "settings.js" as Model

// Стан запитів залишається на сторінці при переходах між вкладками.
Item {
    id: w
    objectName: "nativeSettings"
    property var schema: []
    property var vals: null
    property var defs: ({})
    property var live: null                // «живі» дані карток
    property var job: null
    property var msg: null
    property string sec: App.pref("s_sec", "home")
    property string again               // потрібен перезапуск — чому
    property string doing               // яка дія зараз виконується
    property var got: ({})              // відповіді дій: перевірка, приклад питання…
    property string file                // для чого обираємо файл
    readonly property int gutter: width < 1000 ? 20 : 32
    readonly property int gap: width < 1000 ? 14 : 20
    readonly property int available: Math.min(1320, width - 2 * gutter)
    readonly property int margin: Math.round((width - available) / 2)
    readonly property bool compact: height < 690
    readonly property var layout: Model.build(schema, App.clean)
    readonly property var cur: layout.pages[sec] && layout.pages[sec].cards.length ? layout.pages[sec] : layout.pages.home
    readonly property var group: layout.nav.find(g => g.id === cur.group.id)
    readonly property var rows: Model.index(layout.nav, App.clean)
    readonly property var changed: rows.filter(row => row.field ? isChanged(row.field.key) : customChanged(row.card))
    readonly property string find: search.text.trim()
    property bool changedOnly: false
    readonly property bool listing: changedOnly || !!find
    readonly property var hits: !listing ? [] : find ? Model.search(rows, find) : changed
    property bool failed: false

    function isChanged(key) {
        return !!vals && Model.modified(key, vals, defs)
    }
    function customChanged(card) {
        if (card === "looks") return isChanged("look")
        if (card === "covergal") return isChanged("cover_style")
        if (card === "palette") return isChanged("own_accent")
        return false
    }
    function cancelSearch() {
        search.text = ""
        changedOnly = false
        w.forceActiveFocus()
    }
    function showChanges() {
        cancelSearch()
        changedOnly = true
    }
    function open(id) {
        const reveal = sec !== id || listing
        cancelSearch()
        sec = id
        App.setPref("s_sec", id)
        fl.cancelFlick()
        fl.contentY = 0
        if (reveal) sectionMotion.play(0, 7)
    }
    function openStatus(status) {
        // У відповіді _health кілька різних перевірок мають спільний старий розділ.
        const targets = {
            "Telegram-акаунт": "tgacc", "Бот і канал": "bot", "PIN": "pin", "Автозапуск": "autostart",
            "ffmpeg": "ffmpeg", "Сповіщення": "notifytest", "Публікація": "paused", "Підпис під піснями": "sigpreview"
        }
        const dest = rows.find(r => !r.field && r.card === targets[status[1]])
        if (dest) jump(dest)
        else open(status[3])
    }
    function jumpToKey(key) {
        const row = rows.find(r => r.field && r.field.key === key)
        if (row) jump(row)
    }
    function jump(row) {
        open(row.page)
        Qt.callLater(function() {
            if (w.sec !== row.page || w.listing) return
            for (let i = 0; i < cards.count; i++) {
                const panel = cards.itemAt(i)
                if (panel && panel.entry.id === row.card) {
                    const target = panel.reveal(row.field ? row.field.key : "")
                    col.forceLayout()
                    const y = target.mapToItem(col, 0, 0).y
                    fl.contentY = Math.max(0, Math.min(y - 16, col.height + 18 - fl.height))
                    return
                }
            }
        })
    }
    function requirement(f) {
        for (const part of f.show.split("&")) {
            if (!shown({show: part})) return part.replace(/^!/, "").split(/[~=]/)[0]
        }
        return ""
    }
    function requirementText(key) {
        const row = rows.find(r => r.field && r.field.key === key)
        return (vals[key] ? "вимкни" : "увімкни") + " «" + (row ? row.title : key) + "»."
    }
    function take(r) {
        failed = r.ok === false && !vals
        if (r.defaults) defs = r.defaults
        if (r.values) vals = r.values
        if (r.extra) live = r.extra
        if (r.schema) schema = r.schema      // останнім: картки одразу читають значення
        if (r.job !== undefined) { const was = job; job = r.job; msg = r.msg; if (was && !job && msg && msg.kind === "ok") { App.toast(msg.text, ""); msg = null; App.call("ss", {op: "seen"}) } if (job) poll.restart() }
    }
    readonly property string scaleText: "Новий масштаб застосується після перезапуску програми"
    property int editVersion: 0
    property int pendingWrites: 0
    property bool overlap: false

    // Міст виконує запити у різних потоках. Після кількох одночасних змін беремо
    // спільний стан з диска, бо остання відповідь може містити старі значення.
    function write(data, scale) {
        editVersion++
        if (pendingWrites) overlap = true
        pendingWrites++
        App.call("ss", data, r => {
            pendingWrites--
            if (r.ok && scale) again = scaleText
            if (pendingWrites) return
            if (overlap || r.ok === false) {
                overlap = false
                load()
            } else take(r)
            App.refresh()
        })
    }
    function set(key, v) {
        const o = Object.assign({}, vals)
        o[key] = v
        vals = o
        write({op: "set", key, value: v, schema: key === "test_channel"}, key === "ui_scale")
    }
    function reset(keys) {
        write({op: "reset", keys}, keys.includes("ui_scale"))
    }
    function run(a, data, done) { if (a !== "cover_previews") doing = a; App.call("ss", Object.assign({op: "act", a: a, schema: a === "test_save"}, data || {}), r => { if (doing === a) doing = ""; take(r); if (r.again) again = "Щоб нова версія запрацювала, програму треба перезапустити"; if (done) try { done(r, w) } catch (x) {} }) }     // картку могли вже закрити
    function keep(name, v) { const o = Object.assign({}, got); o[name] = v; got = o }
    function load() {
        const version = editVersion
        App.call("ss", {op: "state"}, r => {
            if (version === editVersion && !pendingWrites) take(r)
            else if (job) poll.restart()
        })
    }
    function pick(what, kind) { file = what; backend.pickFiles(kind) }
    function shown(f) {
        if (!f.show || !vals || !live) return !f.show
        return f.show.split("&").every(p => { if (p === "@pin") return live.pin; if (p[0] === "!") return !vals[p.slice(1)]; if (p.includes("~")) { const [a, b] = p.split("~"); return b.split(",").includes(String(vals[a])) } if (p.includes("=")) { const [a, b] = p.split("="); return String(vals[a]) === b } return !!vals[p] })
    }
    Component.onCompleted: App.open("ss", null, r => { if (!editVersion) take(r) })
    function pollJob(){
        if(!App.visualActive || !job)return
        App.call("ss",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){job=r.job;if(App.visualActive)poll.restart()}
            else load()
        })
    }
    Timer { id:poll; interval:900; onTriggered:w.pollJob() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive && w.job)w.pollJob();else poll.stop()} }
    Connections { target: backend
        function onFilesPicked(json) { const p = JSON.parse(json), f = w.file; w.file = ""
            if (f === "accent") w.run("accent", {color: p[0]}); else if (f === "q_bg_load") w.run("q_bg_load",{paths:p}); else if (f === "cover" || f === "logo") w.run(f, {paths: p}, () => { if (f === "cover") w.keep("covers", null) })
            else if (f === "zip") { w.keep("zip", p); w.run("upd_preview", {paths: p, fresh: false}, r => w.keep("upd", r.ok && !r.same ? r : null)) } else if (f === "json") w.run("import", {paths: p}); else if (f === "backup") w.keep("full", p) } }

    Head {
        x: w.margin; y: w.compact ? 14 : 24; width: w.available
        title: "Налаштування"
        sub: "Зміни зберігаються автоматично"
        Field {
            id: search
            width: Math.min(410, w.available * .41)
            height: 42
            icon: "search"
            hint: "Пошук у налаштуваннях"
            input.rightPadding: text ? 32 : 56
            input.Keys.onEscapePressed: w.cancelSearch()
            input.Keys.onDownPressed: results.step(1)
            input.Keys.onUpPressed: results.step(-1)
            onEdited: w.changedOnly = false
            onAccepted: if (w.listing) results.follow()
            Txt {
                anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                visible: !search.text
                text: "Ctrl+F"
                font.pixelSize: 12
                color: Theme.muted
            }
            Btn {
                visible: !!search.text
                anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter }
                icon: "close"; tip: "Очистити пошук"; kind: "ghost"; width: 30
                onClicked: w.cancelSearch()
            }
        }
    }
    Shortcut {
        sequence: "Ctrl+F"
        enabled: w.visible && !root.locked && !setup.active && !upd.active && !news.active
        onActivated: { search.input.forceActiveFocus(); search.input.selectAll() }
    }
    Keys.onEscapePressed: event => { if (w.listing) w.cancelSearch(); else event.accepted = false }

    Item {
        id: win
        visible: !!w.vals && !!w.live
        x: w.margin
        y: w.compact ? 88 : 106
        width: w.available
        height: parent.height - y - (w.compact ? 14 : 24)
        SettingsNav {
            id: menu
            host: w
            width: w.width < 1000 ? 230 : 254
            height: parent.height
        }
        Item {
            id: pane
            x: menu.width + w.gap
            width: parent.width - x
            height: parent.height

            Column {
                id: bars
                width: parent.width
                spacing: 8
                Strip { m: w.again ? {kind: "info", text: w.again} : null; button: "Потім"; action: "Перезапустити"; onSeen: w.again = ""; onActed: backend.restart() }
                Strip { m: !w.job && w.msg ? w.msg : null; onSeen: { w.msg = null; App.call("ss", {op: "seen"}) } }
                Rectangle {
                    visible: !!w.job; width: parent.width; height: 48; radius: Theme.r(12); color: Theme.a(Theme.accent, .13)
                    Spin { x: 14; anchors.verticalCenter: parent.verticalCenter; scale: .8 }
                    Txt { x: 52; height: 48; width: parent.width - 68; text: w.job ? w.job.label + "…" : ""; font.weight: 500 }
                }
            }
            readonly property int topSpace: bars.height ? bars.height + 10 : 0
            Card {
                id: tabs
                visible: !w.listing && w.cur.id !== "home"
                y: pane.topSpace
                width: col.width
                height: 50
                Row {
                    anchors { fill: parent; margins: 5 }
                    spacing: 4
                    Repeater {
                        model: w.group ? w.group.tabs : []
                        SettingsLink {
                            id: tab
                            required property var modelData
                            label: modelData.title
                            width: (parent.width + parent.spacing) / w.group.tabs.length - parent.spacing
                            height: parent.height
                            selected: w.cur.id === modelData.id
                            onFollow: w.open(modelData.id)
                            Txt {
                                anchors.centerIn: parent
                                width: parent.width - 10
                                horizontalAlignment: Text.AlignHCenter
                                text: tab.label
                                color: tab.ink
                                font.weight: tab.selected ? 700 : 500
                                font.pixelSize: tabs.width < 690 ? 13 : 14
                            }
                        }
                    }
                }
            }
            Flickable {
                id: fl
                transform: sectionMotion.offset
                Reveal { id: sectionMotion; panel: fl; ms: 165 }
                visible: !w.listing
                y: pane.topSpace + (tabs.visible ? tabs.height + 14 : 0)
                width: parent.width
                height: Math.max(0, parent.height - y)
                clip: true
                contentHeight: col.height + 18
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: col
                    width: fl.width - 12
                    spacing: 14
                    Loader {
                        width: parent.width
                        active: w.cur.id === "home" && !!w.live && !!w.vals
                        visible: active
                        sourceComponent: SettingsBanner { host: w }
                    }
                    Repeater {
                        id: cards
                        model: w.cur.cards
                        SettingsGroup {
                            required property var modelData
                            entry: modelData
                            host: w
                        }
                    }
                }
            }
            Bar { view: fl; visible: fl.visible && fl.visibleArea.heightRatio < .999 }
            SettingsResults {
                id: results
                host: w
                visible: w.listing
                width: parent.width
                y: pane.topSpace
                height: Math.max(0, parent.height - y)
            }
        }
    }
    Spin { anchors.centerIn: parent; visible: !win.visible && !w.failed }
    Column {
        visible: w.failed && !win.visible
        anchors.centerIn: parent
        spacing: 12
        Txt { color: Theme.outInk; text: "Не вдалося завантажити налаштування" }
        Btn { anchors.horizontalCenter: parent.horizontalCenter; text: "Спробувати ще"; icon: "refresh"; onClicked: { w.failed = false; w.load() } }
    }
}
