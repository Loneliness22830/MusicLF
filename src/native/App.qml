pragma Singleton
import QtQuick
import QtMultimedia
import "audioRouting.js" as AudioRouting

// Зв'язок із логікою програми: App.call("qs", {op: "state"}, відповідь => …). Робота йде у фоні, вікно не завмирає.
QtObject {
    id: app
    property var waiting: ({})
    property real viewportWidth: 980
    // Visibility governs data refresh; focus governs only visual work.
    property bool foreground: backend.shown
    property bool visualActive: false
    onForegroundChanged: if (foreground) refresh()
    onVisualActiveChanged: {
        backend.setVisualActive(visualActive)
        if (visualActive && Object.keys(retry).length) retryT.start()
        else if (!visualActive) retryT.stop()
    }
    property int seq: 0
    property int mediaSeq: 0
    property int questionRev: 0
    // Coalescing writer lives beyond the editor page, so even the last edit is
    // saved when another tab opens or the window is hidden.
    property var questionPending: ({})
    property bool questionSaving: false
    readonly property bool questionBusy: questionSaving || Object.keys(questionPending).length > 0
    signal questionSaved(var response)
    property Timer questionTimer: Timer { interval: 160; onTriggered: app.flushQuestions() }
    function questionPatch(patch) {
        questionPending=Object.assign({},questionPending,patch)
        if (!questionTimer.running) questionTimer.start()
    }
    function flushQuestions() {
        if (questionSaving || !Object.keys(questionPending).length) return
        questionSaving=true
        const batch=questionPending
        questionPending=({})
        call("qd",{op:"patch",values:batch,revision:++questionRev},r=>{
            questionSaving=false
            if (Object.keys(questionPending).length) flushQuestions()
            else questionSaved(r)
        })
    }
    property string page: ""
    property var hist: []
    property var info: backend.info
    readonly property var ready: ({standby: "Standby.qml", queue: "Queue.qml", today: "Today.qml", "new": "New.qml", batch: "Batch.qml", files: "Files.qml", player: "Player.qml", history: "History.qml", notes: "Notes.qml", moderator: "Moderator.qml", ads: "Ads.qml", questions: "QuestionStudio.qml", settings: "Settings.qml"})   // вкладки, які вже є тут
    signal askSetup(string only)             // майстер: "" — увесь, "tg" — лише вхід у Telegram-акаунт
    signal askUpdate()                       // вікно «Є нова версія»
    signal toast(string text, string kind)
    signal undoOffer(var u)                  // після дії, яку можна повернути: {id, text, sec}
    signal playSong(string url)
    signal stopSounds()
    signal closeVideos()
    signal playList(var list, int at, string key)   // «Плеєр»: грати список із цього місця
    signal pauseVideos()
    property bool playerFocus: false
    property bool playerWaveShown: false
    property bool standbyWaveShown: false
    property string playerFocusLayout: {
        const key = String(pref("pl_focus_layout", "lyrics"))
        return ["lyrics","split","cover","list"].includes(key) ? key : "lyrics"
    }
    function setPlayerFocusLayout(key) {
        if (!["lyrics","split","cover","list"].includes(key)) return
        playerFocusLayout = key
        setPref("pl_focus_layout", key)
    }
    signal togglePlayerFocus()
    signal closePlayerFocus()
    property var deck: null           // програвач списку (створюється, коли вперше вмикають)
    function hush() { stopSounds(); if (deck) deck.pause() }     // заграло щось інше
    function freeFiles() { stopSounds(); closeVideos(); }   // перед публікацією чи видаленням: Windows не дасть чіпати відкритий файл
    signal refresh()                 // запустився планувальник — оновити стан
    property string song: ""          // що зараз грає
    property bool songOn: false
    property real vol: pref("vol", .8)                // гучність — одна на всю програму
    function setVol(v) { vol = v; setPref("vol", v) }
    // One event-driven output route for the whole application. Qt refreshes
    // these value objects on hot-plug and Windows default-device changes.
    property MediaDevices outputDevices: MediaDevices {}
    property string audioPreference: String(pref("audio_output", "") || "")
    readonly property var audioRoute: AudioRouting.resolve(outputDevices.audioOutputs,
                                                            outputDevices.defaultAudioOutput,
                                                            audioPreference)
    readonly property var audioDevice: audioRoute.device
    function setAudioOutput(k) {
        const id = String(k || "")
        if (!audioRoute.rows.some(x => x.k === id)) return
        audioPreference = id
        setPref("audio_output", id)
    }


    // ---- запити. Однакові запити на читання, що ще в дорозі, не повторюються; остання відповідь кожної вкладки
    // запам'ятовується — наступного разу вкладка відкривається одразу з нею, а свіже доходить слідом.
    property var flying: ({})
    property var kept: ({})
    property int visit: 0                    // скільки разів міняли вкладку: відповідь для закритої вкладки вже не потрібна
    readonly property var reads: ({state: 1, post: 1, covers: 1, overview: 1, probe: 1, prepare: 1, progress: 1, rail: 1, words: 1, next_preview: 1})
    readonly property var whole: ({td: "week", qs: "items", hs: "items", fv: "videos", bs: "videos", pl: "items", sb: "up", ss: "schema"})   // ознака повного стану
    property var retry: ({})
    property int retryDelay: 1200
    property Timer retryT: Timer {
        interval: app.retryDelay
        onTriggered: {
            if (!app.visualActive) return
            const q = Object.values(app.retry); app.retry = ({})
            app.retryDelay=Math.min(5500,Math.round(app.retryDelay*1.5))
            q.forEach(x => { if (x.visit === app.visit) app.call(x.service, x.data, x.fn, x.scope) })
        }
    }
    function resetRetries(){retry=({});retryT.stop();retryDelay=1200}

    function prepareMedia(url, done, owner) {
        if (!url) { done(""); return }
        call("media", {op: "prepare", url: String(url), owner: owner || "", nonce: ++mediaSeq}, r => done(r.ok ? r.url || "" : ""))
    }
    function call(service, data, done, scope) {
        const d = data || {}, json = JSON.stringify(d), key = service + json, w = {fn: done || null, scope: scope || null, visit: visit, service: service, data: d, key: key, more: []}
        if (reads[d.op]) {
            if (flying[key]) { flying[key].more.push(w); return }
            flying[key] = w
        } else flying = {}                   // після дії попередні відповіді можуть бути вже старі — питаємо заново
        const id = String(++seq); waiting[id] = w
        backend.call(id, service, json)
    }
    // A hidden/destroyed presentation may still have a request in flight.
    // Keep its backend result/cache, but never call a dead QML function.
    function cancelCalls(scope) {
        if(!scope)return
        const clear=w=>{if(w && w.scope===scope){w.fn=null;w.scope=null}}
        for(const w of Object.values(waiting)){clear(w);for(const x of w.more)clear(x)}
        for(const k of Object.keys(retry))if(retry[k].scope===scope)delete retry[k]
    }
    function answered(id, json) {
        const w = waiting[id]; delete waiting[id]
        const r = JSON.parse(json)
        if (r.undo) undoOffer(r.undo)
        else if (r.note) toast(r.note, r.note_kind || "")
        if (r.ok === false && r.msg) toast(r.msg, "error")
        if (!w) return
        if (flying[w.key] === w) delete flying[w.key]
        if (foreground && whole[w.service] && r[whole[w.service]] !== undefined && r.ok !== false && json.length <= 750000) {
            const cacheKey = w.service + (r.src || "")
            kept[cacheKey] = {t: Date.now(), json: json}
            const keys=Object.keys(kept).sort((a,b)=>kept[b].t-kept[a].t)
            let size=0
            for(const k of keys) { size+=kept[k].json.length; if(size>1500000) delete kept[k] }
        }
        for (const x of [w].concat(w.more)) {
            if (foreground && r.cw && x.fn && (x.data.op === "state" || x.data.op === "post") && x.visit === visit) { retry[x.key] = x; if (visualActive && !retryT.running) retryT.start() }      // щось іще готується (обкладинки) — допитуємо
            if (!r.cw) { delete retry[x.key]; if (!Object.keys(retry).length) retryDelay=1200 }
            if (x.fn) try { x.fn(r) } catch (e) { if (x.visit === visit) throw e }                               // вкладку вже закрито
        }
    }
    // Відкрити вкладку: спершу те, що було на ній минулого разу (якщо fits згоден), і одразу питаємо свіже
    function open(service, extra, take, fits, scope) {
        const k = kept[service + ((extra || {}).src || "")]
        if (k) {
            const r = JSON.parse(k.json); r.job = null; r.msg = null; r.old = true; delete r.sel; delete r.cw
            if (typeof r.now === "number") r.now += Date.now() - k.t
            if (!fits || fits(r)) take(r)
        }
        call(service, Object.assign({op: "state"}, extra || {}), take, scope)
    }
    property Connections hid: Connections { target: backend; function onShownChanged() { if (!backend.shown) { app.kept = ({}); app.resetRetries(); app.visit++ } } }      // у треї пам'ять не займаємо
    function pref(k, d) { const v = backend.pref(k); return v === "" ? d : JSON.parse(v) }
    function setPref(k, v) { backend.setPref(k, JSON.stringify(v)) }
    function go(k) {
        if (!k || k === page) return
        if (page) hist = hist.concat([page]).slice(-12)
        visit++; resetRetries(); page = k; stopSounds(); setPref("page", k)
    }
    function back() { const h = hist.slice(); const k = h.pop(); hist = h; if (k) { visit++; resetRetries(); page = k; stopSounds(); setPref("page", k) } }
    function root(rel) { return info.base + "/" + rel }          // шлях файлу з папки програми
    function openPost(id) { setPref("q_flt", "all"); setPref("q_sel", id); go("queue") }
    function name(k) { const p = info.pages.find(x => x.key === k); return p ? p.name : k }

    function clean(t) { return String(t || "").replace(/[\u{1F000}-\u{1FAFF}\u21BA\u23E9-\u23FA\u25A0-\u27BF\u2B00-\u2BFF\uFE0F]\s*/gu, "").trim() }      // текст без емодзі — для списків
    function plural(n, one, few, many) { const a = n % 10, b = n % 100; return a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many }
    function p2(n) { return String(n).padStart(2, "0") }
    function dur(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ":" + p2(s % 60) }
    function num(n) {
        if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 1 : 2).replace(".", ",") + " млн"
        return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0")
    }
    // Плавна лінія через точки [[x, y], …] — для графіків
    function smooth(P) {
        if (P.length < 2) return "M0,0"
        let d = `M${P[0][0]},${P[0][1]}`
        for (let i = 0; i < P.length - 1; i++) {
            const a = P[Math.max(0, i - 1)], b = P[i], c = P[i + 1], e = P[Math.min(P.length - 1, i + 2)], k = .16
            d += ` C${(b[0] + (c[0] - a[0]) * k).toFixed(1)},${(b[1] + (c[1] - a[1]) * k).toFixed(1)} ${(c[0] - (e[0] - b[0]) * k).toFixed(1)},${(c[1] - (e[1] - b[1]) * k).toFixed(1)} ${c[0].toFixed(1)},${c[1].toFixed(1)}`
        }
        return d
    }
    function scale(v, w, top, bot) {
        const lo = Math.min(...v), hi = Math.max(...v), r = hi - lo || 1
        return v.map((x, i) => [v.length > 1 ? i / (v.length - 1) * w : 0, hi === lo ? (top + bot) / 2 : bot - (x - lo) / r * (bot - top)])
    }
}
