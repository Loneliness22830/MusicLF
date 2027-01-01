import QtQuick
import QtQuick.Shapes

// Новий пост: ліворуч три кроки (файли, підпис, коли), праворуч — як це виглядатиме в каналі, і кнопки
Item {
    id: n
    property var s: null
    property string fmt: App.pref("new_fmt", "")
    property bool d8: App.pref("new_d8", true)
    property string style: App.pref("new_style", "")
    property string target: "main"
    property var pickd: null          // null — найближчий вільний час; "" — без часу; "own" — свій
    property string own: ""
    property bool ask: false
    property bool adding: false
    property bool typed: false        // підпис змінено, але ще не збережено
    readonly property string when: pickd === "own" ? own : pickd !== null ? pickd : s && s.slots.length ? s.slots[0].v : ""
    readonly property bool some: !!s && (!!s.video || s.songs.length > 0)
    readonly property bool add8: fmt === "8d" && d8 && !!s && s.ffmpeg && s.songs.length === 1 && !s.songs[0].e8
    readonly property bool past: !!when && new Date(when) <= new Date()
    readonly property var done: s && s.msg && !s.job ? s.msg : null
    readonly property color tgBg: Theme.dark ? "#0e1621" : "#dfe8f1"
    readonly property color tgIn: Theme.dark ? "#182533" : "#ffffff"
    readonly property color tgLink: Theme.dark ? "#6ab3f3" : "#168acd"
    readonly property color tgDim: Theme.dark ? "#6d7f8f" : "#8a99a6"
    function act(op, extra, then) { App.call("np", Object.assign({op: op, when: when, target: target, add8: add8}, extra || {}), r => { if (r.formats) take(r); if (then) then(r) }) }
    function take(r) {
        const first = !s, was = s && s.job
        s = r
        if (!fmt) fmt = r.fmt
        if (!style) style = r.preset
        if (first || (was && !r.job)) { cap.text = r.caption; typed = false }
        if (was && !r.job) { pickd = null; ask = false; App.refresh(); page.contentY = 0 }
        if (r.job) poll.interval = 600; else if (r.video && !r.video.probe) poll.interval = 900; else poll.interval = 30000
        if(App.visualActive)poll.restart()
    }
    function add(data) { adding = true; App.freeFiles(); act("add", data, r => adding = false) }
    function create(now) { ask = false; typed = false; later.stop(); App.freeFiles(); act("create", {now: now, add8: add8, style: style, text: cap.text}) }
    function whenText() {
        if (!when) return "без часу — вийде за чергою"
        const d = new Date(when), a = new Date(), b = new Date(); a.setHours(0, 0, 0, 0); b.setTime(d.getTime()); b.setHours(0, 0, 0, 0)
        const k = Math.round((b - a) / 864e5)
        return (k === 0 ? "сьогодні" : k === 1 ? "завтра" : App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1)) + " о " + when.slice(11, 16)
    }
    onFmtChanged: if (s) App.setPref("new_fmt", fmt)
    onWhenChanged: if (s && !s.job) act("state")
    onAdd8Changed: if (s && !s.job && s.video) act("state")
    Component.onCompleted: act("state")
    Component.onDestruction: if (typed) App.call("np", {op: "caption", text: cap.text})
    function pollNow(){
        if(!App.visualActive)return
        if(later.running){poll.restart();return}
        if(!s || !s.job){act("state");return}
        App.call("np",{op:"progress"},r=>{
            if(!r.ok){if(App.visualActive)poll.restart();return}
            if(r.job){s=Object.assign({},s,{job:r.job});if(App.visualActive)poll.restart()}
            else act("state")
        })
    }
    Timer { id:poll; interval:30000; onTriggered:n.pollNow() }
    Connections { target:App;function onVisualActiveChanged(){if(App.visualActive && n.s)n.pollNow();else poll.stop()} }
    Timer { id: toEnd; interval: 60; onTriggered: page.contentY = Math.max(0, page.contentHeight - page.height) }
    Timer { id: later; interval: 450; onTriggered: { n.typed = false; n.act("caption", {text: cap.text}) } }
    Connections { target: backend; function onFilesPicked(json) { n.add({paths: JSON.parse(json)}) } }

    DropArea {
        id: drop
        anchors.fill: parent
        onEntered: e => { if (!e.hasUrls || !n.s || n.s.job) e.accepted = false }
        onDropped: e => { if (n.s && !n.s.job) { n.add({urls: e.urls.map(String)}); e.accept(Qt.CopyAction) } }
    }

    Flickable {
        id: page
        width: parent.width - side.width - 34 - 6; height: parent.height; contentHeight: steps.y + steps.height + 30; clip: true; boundsBehavior: Flickable.StopAtBounds
        Head { x: 34; y: 26; width: page.width - 48; title: "Новий пост"; sub: "Файли, підпис, час. Чернетка зберігається сама, навіть якщо закрити програму" }
        Column {
            id: steps
            x: 34; y: 108; width: page.width - 48; spacing: 14; visible: !!n.s

            // ---- готово ----
            Rectangle {
                visible: !!n.done; width: parent.width; height: dt.height + 74; radius: Theme.r(14)
                readonly property color c: !n.done ? Theme.good : n.done.kind === "ok" ? Theme.good : n.done.kind === "warn" ? Theme.warn : Theme.bad
                color: Theme.a(c, .13); border.color: Theme.a(c, .4)
                Icon { x: 16; y: 15; name: n.done && n.done.kind === "ok" ? "done" : "alert"; size: 20; color: parent.c }
                Txt { id: dt; x: 48; y: 15; width: parent.width - 64; text: n.done ? n.done.text : ""; font.weight: 500; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Row { x: 48; y: dt.y + dt.height + 13; spacing: 8
                    Btn { visible: !!n.done && !!n.done.queue; text: "Відкрити в черзі"; kind: "acc"; onClicked: { App.setPref("q_name", n.done.name); App.setPref("q_flt", "all"); n.act("seen"); App.go("queue") } }
                    Btn { text: n.done && n.done.name ? "Ще один пост" : "Зрозуміло"; onClicked: n.act("seen") } }
            }

            // ---- 1. файли ----
            Box {
                solid: true
                icon: "files"; title: "1. Файли"
                Seg { value: n.fmt; items: n.s ? n.s.formats : []; onPicked: k => n.fmt = k }
                Item { width: 1; height: 1 }
                Repeater {
                    model: !n.s ? [] : (n.s.video ? [{n: "video.mp4", video: true, name: n.s.video.name, mb: n.s.video.mb, d: n.s.video.probe ? n.s.video.probe.dur : 0, c: n.s.video.probe ? n.s.video.probe.th : "", sil: !!n.s.video.probe && !!n.s.video.probe.sil}] : []).concat(n.s.songs)
                    Rectangle {
                        id: fr
                        required property var modelData
                        readonly property bool on: !!modelData.u && App.songOn && App.song === modelData.u
                        width: parent.width; height: 58; radius: Theme.r(11); color: Theme.card
                        Rectangle { x: 8; y: 8; width: 42; height: 42; radius: Theme.r(9); color: Theme.box
                            Icon { anchors.centerIn: parent; visible: !fc.ready; name: fr.modelData.video ? "film" : "note"; size: 19; color: Theme.faint } RoundImg { id: fc; songTitle: fr.modelData.video ? "" : fr.modelData.name || ""; anchors.fill: parent; radius: Theme.r(9); source: fr.modelData.c || "" } }
                        Column { x: 62; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 62 - fr2.width - 22; spacing: 2
                            Txt { width: parent.width; text: fr.modelData.name; font.weight: 600; elide: Text.ElideMiddle }
                            Row { spacing: 8; Txt { text: (fr.modelData.video ? "відео" : fr.modelData.e8 ? "пісня, 8D" : "пісня") + (fr.modelData.d ? " · " + App.dur(fr.modelData.d) : "") + " · " + String(fr.modelData.mb).replace(".", ",") + " МБ"; font.pixelSize: 12; color: Theme.muted }
                                Tag { visible: !!fr.modelData.sil; text: "без звуку"; ink: Theme.warn; anchors.verticalCenter: parent.verticalCenter } } }
                        Row { id: fr2; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 4
                            Btn { visible: !!fr.modelData.u; icon: fr.on ? "pause" : "play"; kind: fr.on ? "acc" : "solid"; tip: fr.on ? "Пауза" : "Послухати"; onClicked: App.playSong(fr.modelData.u) }
                            Btn { icon: "close"; kind: "ghost"; tip: "Прибрати з поста (твій файл лишається на місці)"; onClicked: { App.freeFiles(); n.act("remove", {n: fr.modelData.n}) } } }
                    }
                }
                Item {
                    id: zone
                    readonly property bool hot: drop.containsDrag
                    width: parent.width; height: n.some ? 64 : 168
                    PulseWave {
                        visible: !n.some; hollow: true; opacity: zone.hot || zh.hovered ? 1 : .75
                        x: 4; y: zoneHint.y + 23 - height/2; width: zone.width - 8; height: 90
                    }
                    Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                        ShapePath { strokeColor: zone.hot ? Theme.accent : zh.hovered ? Theme.muted : Theme.line2; strokeWidth: zone.hot ? 2 : 1.4; strokeStyle: ShapePath.DashLine; dashPattern: [5, 4]; fillColor: zone.hot ? Theme.a(Theme.accent, .16) : zh.hovered ? Theme.a(Theme.text, .03) : "transparent"
                            PathRectangle { x: 1; y: 1; width: zone.width - 2; height: zone.height - 2; radius: Theme.r(13) } } }
                    HoverHandler { id: zh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: backend.pickFiles("media") }
                    Column { id: zoneHint; visible: !n.some; width: Math.max(1, zone.width - 32); anchors.centerIn: parent; spacing: 7
                        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 46; height: 46; radius: Theme.r(13); color: Theme.a(Theme.accent, .2); Icon { anchors.centerIn: parent; name: zone.hot ? "down" : "plus"; size: 22; color: Theme.link } }
                        Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: zone.hot ? "Відпускай" : "Перетягни сюди відео й пісні або клацни, щоб обрати"; font.weight: 600 }
                        Txt { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
                            text: "mp4 і mp3 можна разом. Програма бере копії, твої файли лишаються на місці"; font.pixelSize: 13; color: Theme.muted } }
                    Row { visible: n.some; anchors.centerIn: parent; spacing: 10
                        Icon { name: zone.hot ? "down" : "plus"; size: 17; color: Theme.link; anchors.verticalCenter: parent.verticalCenter }
                        Txt { text: zone.hot ? "Відпускай" : "Додати ще або замінити відео"; color: Theme.text2; font.weight: 500 } }
                    Rectangle { visible: n.adding; anchors.fill: parent; radius: Theme.r(13); color: Theme.a(Theme.bg, .75); Row { anchors.centerIn: parent; spacing: 12; Spin { } Txt { height: 26; text: "Копіюю…" } } }
                }
                Row { visible: n.fmt === "8d" && !!n.s && n.s.ffmpeg && n.s.songs.length === 1 && !n.s.songs[0].e8; spacing: 14
                    Sw { on: n.d8; text: "Додати 8D-версію цієї пісні"; onToggled: v => { n.d8 = v; App.setPref("new_d8", v) } } }
                Flow { visible: n.add8; width: parent.width; spacing: 7
                    Repeater { model: n.s ? n.s.presets : []; Pick { required property var modelData; text: modelData.t; on: n.style === modelData.k; onClicked: { n.style = modelData.k; App.setPref("new_style", n.style) } } } }
                Txt {
                    width: parent.width; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; visible: !!text
                    text: { const s = n.s; if (!s) return ""; const k = s.songs.length
                        if (n.fmt === "8d" && k === 1 && !s.ffmpeg) return "Щоб програма зробила 8D, потрібен ffmpeg (winget install ffmpeg), або додай 8D-файл другою піснею."
                        if (n.fmt === "8d" && k === 2 && !s.songs[1].e8) return "Друга пісня не схожа на 8D: у назві немає «8D». Пост піде з двома різними піснями."
                        if (n.fmt === "two" && k === 1) return "Формат «2 пісні»: додай ще одну."
                        if (n.fmt === "one" && k === 2) return "Формат «1 пісня», а додано дві. Зайву можна прибрати."
                        if (n.fmt === "video" && k) return "Формат «Лише відео»: пісні можна прибрати."
                        return s.tags }
                }
                Btn { id: wipe; property bool sure: false; visible: n.some; kind: sure ? "redfill" : "ghost"; text: sure ? "Очистити чернетку? Натисни ще раз" : "Очистити чернетку"; onClicked: { if (sure) { sure = false; App.freeFiles(); later.stop(); n.typed = false; cap.text = ""; n.act("clear") } else { sure = true; calm.restart() } } Timer { id: calm; interval: 4000; onTriggered: wipe.sure = false } }
            }

            // ---- 2. підпис ----
            Box {
                solid: true
                icon: "pen"; title: "2. Підпис до відео"
                Area { id: cap; hint: "Можна лишити порожнім: піде стандартний підпис із налаштувань"; onEdited: t => { n.typed = true; later.restart() } }
                Flow { width: parent.width; spacing: 6
                    Repeater { model: n.s ? n.s.vars : []; Pick { required property var modelData; height: 28; text: modelData.k.slice(1, -1); tip: modelData.k + " — " + modelData.t; onClicked: cap.insert(modelData.k) } } }
                Txt { width: parent.width; visible: !!text; font.pixelSize: 13; wrapMode: Text.Wrap; elide: Text.ElideNone
                    readonly property int len: n.s ? n.s.shown.length : 0
                    color: n.s && len > n.s.limit ? Theme.bad : Theme.muted
                    text: !n.s ? "" : len > n.s.limit ? "Задовгий: " + len + " із " + n.s.limit + " символів" : cap.text && !n.s.video && n.s.songs.length ? "Підпис іде під відео, а відео в пості немає. Його не буде видно." : "" }
            }

            // ---- 3. коли ----
            Box {
                solid: true
                icon: "calendar"; title: "3. Коли"
                Seg { visible: !!n.s && n.s.test; value: n.target; items: n.s ? [{k: "main", t: n.s.names.main || "Основний канал"}, {k: "test", t: "Тестовий: " + n.s.names.test}] : []; onPicked: k => { n.target = k; n.act("state") } }
                Flow { width: parent.width; spacing: 7
                    Repeater { model: n.s ? n.s.slots : []; Pick { required property var modelData; required property int index; icon: "clock"; text: modelData.t; on: n.pickd !== "own" && n.when === modelData.v; tip: index ? "" : "Найближчий вільний час за твоїм розкладом"; onClicked: n.pickd = modelData.v } }
                    Pick { text: "Без часу"; tip: "Стане в кінець черги, час можна призначити потім"; on: n.pickd === "" || (n.pickd === null && !n.when); onClicked: n.pickd = "" }
                    Pick { text: "Свій час"; icon: "calendar"; on: n.pickd === "own"; onClicked: { if (!n.own) n.own = n.when; n.pickd = "own"; toEnd.restart() } } }
                Row { visible: n.pickd === "own"; spacing: 10; topPadding: 3
                    DatePick { value: n.own; onPicked: v => n.own = v }
                    Txt { visible: n.past; height: 34; text: "цей час уже минув: пост вийде одразу"; color: Theme.warnInk; font.pixelSize: 13 } }
            }
        }
    }
    Bar { view: page }
    Spin { x: page.width / 2; y: 300; visible: !n.s }

    // ---------------- перегляд і кнопки ----------------
    Item {
        id: side
        anchors { right: parent.right; rightMargin: 34 } y: 26; width: Math.max(320, Math.min(430, n.width * .34)); height: parent.height - 52
        Card { anchors.fill: parent; radius: Theme.r(16); }

        Rectangle { x: 16; y: 13; width: 36; height: 36; radius: Theme.r(18); color: Theme.accent
            Txt { visible: !App.info.logo; anchors.centerIn: parent; text: App.info.name.charAt(0).toUpperCase(); font.weight: 700; color: "#fff" } RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: Theme.r(18); source: App.info.logo } }
        Txt { x: 62; y: 12; width: side.width - 78; text: App.info.name; font.weight: 600; font.pixelSize: 15 }
        Txt { x: 62; y: 32; width: side.width - 78; text: "як виглядатиме в " + (n.s ? n.s.names[n.target] || "каналі" : "каналі"); font.pixelSize: 12; color: Theme.muted }

        Rectangle {
            id: chat
            x: 1; y: 62; width: parent.width - 2; height: parent.height - y - foot.height - 28; color: n.tgBg
            Column { visible: !n.some; anchors.centerIn: parent; spacing: 8; width: parent.width - 60
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "send"; size: 36; color: n.tgDim; weight: 1.2 }
                Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Тут з'явиться пост, щойно додаси файли"; color: n.tgDim; wrapMode: Text.Wrap; elide: Text.ElideNone } }
            Flickable {
                id: feed
                visible: n.some; anchors.fill: parent; contentHeight: msgs.height + 28; clip: true; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: msgs
                    x: 12; y: 14; width: feed.width - 24; spacing: 8
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: dl.implicitWidth + 22; height: 24; radius: Theme.r(12); color: Theme.dark ? "#1e2c3a" : Theme.a("#5d7f9e", .55); Txt { id: dl; anchors.centerIn: parent; text: n.when ? n.whenText() : "без часу"; font.pixelSize: 12; font.weight: 600; color: "#fff"; elide: Text.ElideNone } }

                    Rectangle {
                        id: vb
                        readonly property var v: n.s ? n.s.video : null
                        readonly property bool flat: poster.ready && poster.wide
                        visible: !!v; width: flat ? Math.min(parent.width, 380) : Math.min(parent.width * .7, 232); height: pic.height + (vt.visible ? vt.height + 18 : 0) + (vt.visible ? 16 : 0); radius: Theme.r(14); color: n.tgIn
                        Item { id: pic; width: parent.width; height: vb.flat ? width * 9 / 16 : Math.min(340, width * 1.45)
                            Rectangle { anchors.fill: parent; radius: Theme.r(14); color: "#000" }
                            RoundImg { id: poster; anchors.fill: parent; radius: Theme.r(14); visible: !vid.active; source: vb.v && vb.v.probe ? vb.v.probe.th : "" }
                            Rectangle { visible: !vid.active; anchors.centerIn: parent; width: 54; height: 54; radius: Theme.r(27); color: Qt.rgba(0, 0, 0, .5); Icon { anchors.centerIn: parent; name: "play"; size: 27; color: "#fff" }
                                HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: { vid.setSource("Video.qml", {url: backend.file(vb.v.vpath)}); vid.active = true } } }
                            Rectangle { visible: !vid.active && !!vb.v && !!vb.v.probe; x: 9; y: 9; width: vd.implicitWidth + 14; height: 20; radius: Theme.r(10); color: Qt.rgba(0, 0, 0, .5); Txt { id: vd; anchors.centerIn: parent; text: vb.v && vb.v.probe ? App.dur(vb.v.probe.dur) : ""; color: "#fff"; font.pixelSize: 11; font.weight: 600 } }
                            Loader { id: vid; anchors.fill: parent; active: false; readonly property string own: vb.v ? vb.v.vpath + vb.v.name + vb.v.mb : ""; onOwnChanged: { active = false; source = "" } }
                            Connections { target: App; function onCloseVideos() { vid.active = false; vid.source = "" } } }
                        Txt { id: vt; visible: !!text; x: 12; y: pic.height + 9; width: parent.width - 24; text: n.s ? n.s.shown : ""; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.15; color: Theme.text }
                        Txt { anchors { right: parent.right; rightMargin: 11; bottom: parent.bottom; bottomMargin: 7 } text: n.when ? n.when.slice(11, 16) : ""; font.pixelSize: 11; color: vt.visible ? n.tgDim : "#fff" }
                    }

                    component Song: Column {
                        id: sg
                        property var m
                        property bool made: false
                        width: Math.min(msgs.width, 330); spacing: 4
                        Rectangle { width: parent.width; height: 66 + (sgt.visible ? sgt.height + 6 : 0) + 6; radius: Theme.r(14); color: n.tgIn
                            readonly property bool on: !sg.made && App.songOn && App.song === sg.m.u
                            Rectangle { x: 11; y: 11; width: 46; height: 46; radius: Theme.r(23); color: n.tgLink
                                RoundImg { anchors.fill: parent; radius: Theme.r(23); source: sg.m.c || "" }
                                Rectangle { anchors.fill: parent; radius: Theme.r(23); color: Qt.rgba(0, 0, 0, sg.m.c ? .28 : 0) }
                                Icon { anchors.centerIn: parent; name: parent.parent.on ? "pause" : "play"; size: 22; color: "#fff" }
                                HoverHandler { enabled: !sg.made; cursorShape: Qt.PointingHandCursor } TapHandler { enabled: !sg.made; onTapped: App.playSong(sg.m.u) } }
                            Txt { x: 68; y: 14; width: parent.width - 80; text: sg.m.t + (sg.made ? " (8D)" : ""); font.weight: 600; color: Theme.text }
                            Txt { x: 68; y: 35; width: parent.width - 80; text: sg.made ? "8D з'явиться під час створення" : App.dur(sg.m.d) + (sg.m.a ? " · " + sg.m.a : ""); font.pixelSize: 13; color: n.tgDim }
                            Text { id: sgt; visible: !!text; x: 13; y: 66; width: parent.width - 60; text: n.s ? n.s.sig : ""; textFormat: Text.StyledText; linkColor: n.tgLink; color: Theme.text; font.family: Theme.font; font.pixelSize: 14; wrapMode: Text.Wrap }
                            Txt { anchors { right: parent.right; rightMargin: 11; bottom: parent.bottom; bottomMargin: 7 } text: n.when ? n.when.slice(11, 16) : ""; font.pixelSize: 11; color: n.tgDim } }
                        Row { id: sbt; visible: !!n.s && n.s.btns.length > 0; width: parent.width; spacing: 4
                            Repeater { model: n.s ? n.s.btns : []; Rectangle { required property string modelData; width: (sbt.width - 4 * (n.s.btns.length - 1)) / n.s.btns.length; height: 34; radius: Theme.r(9); color: Theme.dark ? "#22364a" : Theme.a("#5d7f9e", .5); Txt { anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 12); text: modelData; font.pixelSize: 13; font.weight: 500; color: "#fff" } } } }
                    }
                    Repeater { model: n.s ? n.s.songs : []; Song { required property var modelData; m: modelData } }
                    Loader { active: n.add8; visible: active; sourceComponent: Song { m: n.s.songs[0]; made: true } }
                }
            }
            Bar { view: feed; visible: n.some && feed.visibleArea.heightRatio < .999 }
        }

        Column {
            id: foot
            x: 16; anchors { bottom: parent.bottom; bottomMargin: 16 } width: parent.width - 32; spacing: 9
            Column { width: parent.width; spacing: 5; visible: n.some
                Repeater { model: n.s ? n.s.checks.slice(0, 3) : []
                    Row { required property var modelData; spacing: 8; Icon { name: "alert"; size: 15; y: 2; color: modelData.k === "bad" ? Theme.bad : Theme.warn } Txt { width: foot.width - 24; text: modelData.t; font.pixelSize: 12; color: Theme.text2; wrapMode: Text.Wrap; elide: Text.ElideNone; maximumLineCount: 3 } } }
                Row { visible: !!n.s && !n.s.checks.length; spacing: 8; Icon { name: "done"; size: 15; y: 2; color: Theme.good } Txt { text: "Перевірку пройдено"; font.pixelSize: 12; color: Theme.text2 } } }
            Btn { width: parent.width; implicitHeight: 42; kind: "acc"; enabled: n.some && !n.adding; text: n.when ? "У чергу: " + n.whenText() : "У чергу без часу"; onClicked: n.create(false) }
            Btn { visible: !n.ask; width: parent.width; implicitHeight: 38; enabled: n.some && !n.adding; text: n.target === "test" ? "Опублікувати зараз у тестовий канал" : "Опублікувати зараз"; tip: "Одразу в канал, без черги й розкладу"; onClicked: { if (n.target === "test") n.create(true); else n.ask = true } }
            Rectangle { visible: n.ask; width: parent.width; height: 38; radius: Theme.r(10); color: Theme.a(Theme.accent, .18)
                Txt { x: 13; height: parent.height; width: parent.width - 130; text: "Просто зараз" + (n.s && n.s.names.main ? " у " + n.s.names.main : "") + "?"; font.weight: 500; font.pixelSize: 13 }
                Row { anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter } spacing: 4; Btn { text: "Так"; kind: "acc"; implicitHeight: 28; onClicked: n.create(true) } Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; onClicked: n.ask = false } } }
        }
    }
    Busy { anchors.fill: parent; job: n.s ? n.s.job : null }
}
