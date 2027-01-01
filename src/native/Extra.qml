import QtQuick

// «Живі» картки налаштувань: бот, PIN, оновлення, копії, кошик… kind — яка саме, host — сторінка налаштувань
Item {
    id: e
    property var host: null
    property string kind
    readonly property var live: host ? host.live : null
    readonly property var v: host ? host.vals : null
    readonly property var got: host ? host.got : ({})
    readonly property bool none: !v || !live || (kind === "ab" && !live.ab) || (kind === "spotify" && !v.spotify_enabled) || (kind === "cloud" && !v.cloud_on)
    readonly property bool idle: !!host && !host.doing && !host.job
    readonly property var map: ({health: cHealth, bot: cBot, testch: cTest, tgacc: cAcc, sigpreview: cSig, capvars: cVars, ab: cAb, profiles: cProf, spotify: cSpot, cover: cCover, covergal: cGal, songtools: cSongs, ffmpeg: cFf, logo: cLogo, notifytest: cNt, digest: cDig, chat: cChat, pair: cPair, qstudio: cQStudio, qnow: cQ, qarm: cQarm, qbg: cQbg, weekly: cWeek, palette: cPal, looks: cLooks, trash: cTrash, account: cAccount, disk: cDisk, cloud: cCloud, autostart: cAuto, pin: cPin, selfcheck: cCheck, update: cUpd, backup: cBack, move: cMove})
    function act(a, d, done) { host.run(a, d, done) }
    width: parent ? parent.width : 0; height: !none && ld.item && ld.item.implicitHeight > 0 ? ld.item.implicitHeight + 16 : 0
    Loader { id: ld; y: 8; width: parent.width; active: !!e.host && !!e.live && !!e.v; sourceComponent: e.map[e.kind] || null }

    component Note: Txt { width: parent ? parent.width : 0; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.2; visible: !!text }
    component Lab: Txt { width: parent ? parent.width : 0; font.pixelSize: 13; font.weight: 600; color: Theme.text2; topPadding: 6 }
    component Kv: Column { id: kv; property var rows: []; property real first: 210; width: parent ? parent.width : 0; spacing: 7
        Repeater { model: kv.rows; Row { required property var modelData; width: kv.width; spacing: 12; Txt { width: kv.first; text: App.clean(modelData[0]); font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone } Txt { width: parent.width - kv.first - 12; text: App.clean(modelData[1]); font.pixelSize: 13; font.weight: 500; wrapMode: Text.Wrap; elide: Text.ElideNone } } } }
    component Res: Column { id: rs; property var rows: []; width: parent ? parent.width : 0; spacing: 9; visible: rows.length > 0
        Repeater { model: rs.rows; Item { required property var modelData; width: rs.width; height: Math.max(20, rt.height)
            Icon { y: 1; name: modelData[0] === "ok" ? "check" : "alert"; size: 16; weight: 2; color: modelData[0] === "ok" ? Theme.goodInk : modelData[0] === "bad" ? Theme.badInk : Theme.warnInk }
            Txt { id: rt; x: 26; width: parent.width - 26; textFormat: Text.StyledText; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; lineHeight: 1.2; text: "<b>" + e.esc(App.clean(modelData[1])) + "</b>" + (modelData[2] ? " · " + e.esc(modelData[2]) : "") } } } }
    component Ask: Row { id: ak; property string text; property string ask; property string yes: "Так"; property string icon; property bool on: false; signal agreed(); spacing: 7
        Btn { visible: !ak.on; text: ak.text; icon: ak.icon; kind: "red"; enabled: e.idle; onClicked: ak.on = true }
        Txt { visible: ak.on; height: 32; text: ak.ask; font.pixelSize: 13; font.weight: 500; elide: Text.ElideNone }
        Btn { visible: ak.on; text: ak.yes; kind: "redfill"; onClicked: { ak.on = false; ak.agreed() } } Btn { visible: ak.on; text: "Ні"; onClicked: ak.on = false } }
    function esc(t) { return String(t || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }

    Component {
        id: cHealth
        Grid {
            id: health
            columns: width >= 720 ? 2 : 1
            columnSpacing: 14
            rowSpacing: 4
            Repeater {
                model: e.live.health
                SettingsLink {
                    id: status
                    required property var modelData
                    readonly property color tone: modelData[0] === "ok" ? Theme.goodInk : modelData[0] === "bad" ? Theme.badInk : Theme.warnInk
                    width: (health.width - (health.columns - 1) * health.columnSpacing) / health.columns
                    height: Math.max(54, copy.height + 16)
                    label: App.clean(modelData[1]) + ". " + App.clean(modelData[2])
                    onFollow: {
                        if (modelData[1] === "Бот і канал" && !e.live.bot.ok) App.askSetup("")
                        else e.host.openStatus(modelData)
                    }
                    Rectangle { width: parent.width; height: 1; color: Theme.line }
                    Icon {
                        x: 6
                        anchors.verticalCenter: parent.verticalCenter
                        name: status.modelData[0] === "ok" ? "done" : "alert"
                        size: 18
                        color: status.tone
                    }
                    Column {
                        id: copy
                        x: 36
                        width: parent.width - 64
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 3
                        Txt { width: parent.width; text: App.clean(status.modelData[1]); font.weight: 600; font.pixelSize: 13 }
                        Txt {
                            width: parent.width
                            text: App.clean(status.modelData[2])
                            font.pixelSize: 12
                            color: Theme.muted
                            wrapMode: Text.Wrap
                            elide: Text.ElideNone
                        }
                    }
                    Icon { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } name: "right"; size: 14; color: Theme.muted }
                }
            }
        }
    }

    Component { id: cBot; Column { spacing: 11
        Kv { first: 90; rows: [["Токен", e.live.bot.has_token ? e.live.bot.mask : "не заповнено"], ["Канал", e.live.bot.channel || "не заповнено"]] }
        Note { visible: !e.live.bot.ok; text: e.live.bot.problem; color: Theme.badInk }
        Row { width: parent.width; spacing: 9
            Field { id: tk; width: (parent.width - 9) * .58; secret: true; hint: e.live.bot.has_token ? "Новий токен (порожньо — лишити старий)" : "Токен від @BotFather" }
            Field { id: chn; width: (parent.width - 9) * .42; hint: e.live.bot.channel || "@канал або t.me/…" } }
        Row { spacing: 8; Btn { kind: "acc"; enabled: e.idle && (!!tk.text.trim() || !!chn.text.trim()); text: e.host.doing === "bot_save" ? "Перевіряю…" : "Перевірити й зберегти"; onClicked: e.act("bot_save", {token: tk.text.trim(), channel: chn.text.trim()}, (r, h) => { h.keep("bot", r.results || []); if (r.ok) { tk.text = ""; chn.text = "" } }) }
            Btn { visible: e.live.bot.ok; enabled: e.idle; text: e.host.doing === "bot_check" ? "Перевіряю…" : "Перевірити зв'язок"; onClicked: e.act("bot_check", {fresh: false}, (r, h) => h.keep("bot", r.results || [])) } }
        Res { rows: e.got.bot || [] } } }

    Component { id: cTest; Column { spacing: 11
        Row { width: parent.width; spacing: 8; Field { id: tc; width: Math.min(300, parent.width - (e.live.test ? 338 : 130)); text: e.live.test; hint: "@мій_тестовий_канал"; onAccepted: ts.clicked() }
            Btn { id: ts; kind: "acc"; text: "Зберегти"; enabled: e.idle && tc.text.trim() !== e.live.test; onClicked: e.act("test_save", {channel: tc.text.trim()}) }
            Btn { visible: !!e.live.test; enabled: e.idle; text: e.host.doing === "bot_check" ? "Перевіряю…" : "Перевірити"; onClicked: e.act("bot_check", {which: "test", fresh: false}, (r, h) => h.keep("test", r.results || [])) }
            Btn { visible: !!e.live.test; kind: "red"; text: "Прибрати"; enabled: e.idle; onClicked: { tc.text = ""; e.host.keep("test", []); e.act("test_save", {channel: ""}) } } }
        Res { rows: e.got.test || [] } } }

    Component { id: cAcc; Column { spacing: 11; Res { rows: [[e.live.tg.ok ? "ok" : "warn", e.live.tg.ok ? "Вхід виконано" : "Вхід не виконано", ""]] } Btn { icon: "out"; text: e.live.tg.ok ? "Увійти ще раз" : "Увійти"; kind: e.live.tg.ok ? "solid" : "acc"; onClicked: App.askSetup("tg") } } }
    Component { id: cAccount; Column { spacing: 11; Note { visible: !e.live.account; text: "Поки нічого не збережено. З'явиться, щойно підключиш бота й канал." } Kv { visible: !!e.live.account; first: 150; rows: !e.live.account ? [] : [["Бот", e.live.account.bot ? "@" + e.live.account.bot : "збережено"], ["Канал", e.live.account.channel], ["Telegram-акаунт", e.live.account.tg ? e.live.account.tg_name || "вхід збережено" : "без входу"]] } Ask { visible: !!e.live.account; text: "Забути"; ask: "Забути збережені дані?"; onAgreed: e.act("account_forget") } } }

    Component { id: cSig; Column { spacing: 9
        Lab { text: "Так виглядатиме під піснею" }
        Rectangle { width: parent.width; height: sg.height + 24; radius: Theme.r(11); color: Theme.field; Txt { id: sg; x: 14; y: 12; width: parent.width - 28; textFormat: Text.RichText; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; text: e.live.sig ? "<style>a{color:" + Theme.link + ";text-decoration:none}</style>" + e.live.sig.replace(/\n/g, "<br>") : "без підпису" } }
        Row { visible: e.live.sig_btns.length > 0; spacing: 7; Repeater { model: e.live.sig_btns; Rectangle { required property string modelData; width: bt.implicitWidth + 28; height: 32; radius: Theme.r(8); color: Theme.a(Theme.accent, .2); Txt { id: bt; anchors.centerIn: parent; text: modelData; font.pixelSize: 13; font.weight: 500; elide: Text.ElideNone } } } }
        Btn { visible: !!e.live.bot.suggest && e.live.bot.suggest !== e.v.sig_url; icon: "link"; text: "Підставити посилання на мій канал"; onClicked: e.act("use_link", {url: e.live.bot.suggest}) } } }

    Component { id: cVars; Column { id: vr; property bool open: false; spacing: 10; Btn { text: "Змінні для підпису"; icon: vr.open ? "up" : "down"; kind: "ghost"; onClicked: vr.open = !vr.open } Kv { visible: vr.open; first: 130; rows: e.live.capvars } } }
    Component { id: cAb; Note { text: App.clean(e.live.ab) } }

    Component { id: cProf; Column { spacing: 6
        Repeater { model: e.live.profiles.names; Rectangle { id: pr; required property string modelData; readonly property bool on: modelData === e.live.profiles.active; width: parent.width; height: 42; radius: Theme.r(10); color: Theme.field
            Icon { visible: pr.on; x: 13; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 15; weight: 2.2; color: Theme.link } Txt { x: 38; height: 42; width: parent.width - 260; text: pr.modelData; font.weight: 500 }
            Row { anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter } spacing: 5; Btn { visible: !pr.on && !dl.on; text: "Застосувати"; enabled: e.idle; onClicked: e.act("profile_apply", {name: pr.modelData}) } Ask { id: dl; text: "Видалити"; ask: "Видалити профіль?"; onAgreed: e.act("profile_del", {name: pr.modelData}) } } } }
        Row { width: parent.width; spacing: 8; Field { id: pn; width: 260; hint: "Назва, напр. Відпустка"; onAccepted: ps.clicked() } Btn { id: ps; text: "Зберегти поточні"; kind: "acc"; enabled: e.idle && !!pn.text.trim(); onClicked: e.act("profile_save", {name: pn.text.trim()}, (r, h) => { if (r.ok) pn.text = "" }) } } } }

    Component { id: cSpot; Row { visible: !!e.v.spotify_enabled; spacing: 8; Txt { height: 32; text: "У папці spotify пісень: " + e.live.spotify.n; font.pixelSize: 13; color: Theme.muted; rightPadding: 6 } Btn { icon: "files"; text: "Відкрити"; onClicked: e.act("open_spotify", {fresh: false}) } Btn { text: "Додати з архіву"; tip: "Скопіювати пісні з усіх уже опублікованих постів"; enabled: e.idle; onClicked: e.act("spotify_fill") } } }

    component Art: Row { id: ar; property string src; property string what; property string note; property bool square: false; spacing: 14
        Rectangle { visible: !!ar.src; width: 76; height: 76; radius: Theme.r(10); color: Theme.field; clip: true; Image { anchors.fill: parent; source: ar.src; cache: false; asynchronous: true; fillMode: ar.square ? Image.PreserveAspectCrop : Image.PreserveAspectFit; sourceSize { width: 160; height: 160 } } }
        Column { width: ar.width - (ar.src ? 90 : 0); anchors.verticalCenter: parent.verticalCenter; spacing: 9
            Row { spacing: 8; Btn { icon: "image"; text: ar.src ? "Замінити" : "Обрати картинку"; enabled: e.idle; onClicked: e.host.pick(ar.what, "image") } Ask { visible: !!ar.src; text: "Прибрати"; ask: "Прибрати?"; onAgreed: e.act(ar.what, {}, (r, h) => h.keep("covers", null)) } }
            Note { text: ar.note } } }
    Component { id: cCover; Art { src: e.live.cover; what: "cover"; square: true; note: !e.live.cover ? "Без своєї обкладинки пісні лишаться зі своїми." : e.v.tag_cover_mode === "replace" && e.v.tag_auto ? "Ставиться в кожну нову пісню." : "Збережена, але не ставиться: обери «Ставити мою»." } }
    Component { id: cLogo; Art { src: e.live.logo; what: "logo"; note: e.live.logo ? "" : "Найкраще підходить PNG з прозорим тлом." } }

    Component { id: cGal; Column { id: gl; spacing: 10
        readonly property var all: e.got.covers ? e.got.covers.items : []
        readonly property int cols: Math.max(3, Math.floor((width + 10) / 142)); readonly property real cell: (width - (cols - 1) * 10) / cols
        function ask() { if (!e.got.covers) e.host.run("cover_previews", {fresh: false}, (r, h) => { if (r.ok) h.keep("covers", r) }) }
        Component.onCompleted: ask(); Connections { target: e.host; function onGotChanged() { if (e.got.covers === null) gl.ask() } }
        Note { text: e.got.covers && !e.got.covers.own ? "Своєї обкладинки ще немає, тому тут зразок." : "" }
        Row { visible: !gl.all.length; spacing: 12; Spin { scale: .8 } Txt { height: 28; text: "Готую зразки…"; font.pixelSize: 13; color: Theme.muted } }
        component Cell: Rectangle { id: ce; property var it: []; property bool on: false; width: gl.cell; height: gl.cell + 44; radius: Theme.r(12); color: on ? Theme.a(Theme.accent, Theme.dark ? .24 : .13) : ch.hovered ? Theme.a(Theme.text, .06) : Theme.field; border.width: 1.5; border.color: on ? Theme.accent : "transparent"
            Image { x: 9; y: 9; width: parent.width - 18; height: width; source: ce.it[3] || ""; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
            Txt { x: 9; y: parent.width - 3; width: parent.width - 18; height: 18; text: ce.it[1] || ""; font.pixelSize: 12; font.weight: 600; horizontalAlignment: Text.AlignHCenter } Txt { x: 9; y: parent.width + 14; width: parent.width - 18; text: ce.it[2] || ""; font.pixelSize: 11; color: Theme.muted; horizontalAlignment: Text.AlignHCenter }
            HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: e.host.set("cover_style", ce.it[0]) } }
        Flow { width: parent.width; spacing: 10; Repeater { model: gl.all.filter(a => a[0] !== "season"); Cell { required property var modelData; it: modelData; on: e.v.cover_style === modelData[0] } } }
        Lab { visible: gl.all.length > 0; text: "Сезонне кільце: змінюється за порою року й на свята" }
        Flow { width: parent.width; spacing: 10; Repeater { model: gl.all.filter(a => a[0] === "season"); Cell { required property var modelData; it: modelData; on: e.v.cover_style === "season" } } } } }

    Component { id: cSongs; Column { spacing: 9; Note { visible: (e.v.audio_loudnorm || e.v.audio_trim) && !e.live.ffmpeg; color: Theme.warnInk; text: "Потрібен ffmpeg: winget install ffmpeg" }
        Row { spacing: 8; Btn { icon: "refresh"; text: "Обробити пісні в черзі"; tip: "Застосувати поточні налаштування до пісень, які вже в черзі"; enabled: e.idle; onClicked: e.act("tag_queue") } Btn { text: "Перевірити пісні черги"; tip: "Пісні, які Telegram показує як файл (усередині не MP3), перекодуються"; enabled: e.idle; onClicked: e.act("fix_songs") } } } }
    Component { id: cFf; Res { rows: [e.live.ffmpeg ? ["ok", "ffmpeg є", ""] : ["warn", "ffmpeg не знайдено", "стискати нічим. Встанови: winget install ffmpeg"]] } }

    component One: Item { id: on1; property string text; property string a; property string busy: "Надсилаю…"; property string icon: "send"; property bool can: true; property string why; implicitHeight: 32
        Row { spacing: 12; Btn { icon: on1.icon; text: e.host.doing === on1.a ? on1.busy : on1.text; enabled: e.idle && on1.can; onClicked: e.act(on1.a) } Txt { visible: !on1.can; height: 32; text: on1.why; font.pixelSize: 13; color: Theme.muted } } }
    Component { id: cNt; One { a: "notify_test"; text: "Тестове сповіщення"; can: !!e.v.notify_chat_id; why: "Спершу вкажи свій chat id" } }
    Component { id: cDig; One { a: "digest_now"; text: "Надіслати зараз"; can: !!e.v.notify_chat_id; why: "Спершу вкажи свій chat id у «Сповіщеннях»" } }
    Component { id: cWeek; One { a: "weekly_try"; text: e.live.test ? "Пробний у тестовий канал" : "Пробний мені в чат"; can: e.live.bot.ok; why: "Спершу підключи бота" } }

    Component { id: cChat; Column { id: cc; property bool open: false; spacing: 10
        Kv { first: 90; rows: [["Стан", (({running: "працює", starting: "запускається…", error: "помилка", off: "вимкнено"})[e.live.chat.state] || e.live.chat.state) + (e.live.chat.detail ? " · " + e.live.chat.detail : "")]].concat(e.live.chat.user ? [["Бот", "@" + e.live.chat.user]] : []) }
        Row { spacing: 8; Btn { visible: !!e.live.chat.user; icon: "out"; text: "Відкрити бота"; onClicked: backend.web("https://t.me/" + e.live.chat.user) } Btn { text: "Що вміє бот"; icon: cc.open ? "up" : "down"; kind: "ghost"; onClicked: cc.open = !cc.open } }
        Kv { visible: cc.open; first: 130; rows: e.live.chat.cmds.map(c => ["/" + c[0], c[1]]) } } }
    Component { id: cPair; Column { spacing: 9
        Row { spacing: 8; Txt { height: 32; text: "Відправ своєму боту:"; font.pixelSize: 13 } Rectangle { width: pc.implicitWidth + 24; height: 32; radius: Theme.r(8); color: Theme.field; Txt { id: pc; anchors.centerIn: parent; text: "/start " + e.live.chat.code; font.weight: 600; elide: Text.ElideNone } } Btn { icon: "copy"; tip: "Скопіювати"; onClicked: { backend.copy("/start " + e.live.chat.code); App.toast("Скопійовано", "") } } Btn { text: "Новий код"; kind: "ghost"; enabled: e.idle; onClicked: e.act("pair_new") } }
        Note { text: "Мають доступ: " + (e.live.chat.ids.join(", ") || "нікого") } } }

    Component { id: cQStudio; Column { spacing:9
        Btn { text:"Відкрити Питання дня"; icon:"questions"; kind:"acc"; onClicked:App.go("questions") }
    }}
    Component { id: cQarm; Column { spacing:9
        Note { text: e.v.q_target === "chat" ? "Питання надсилатимуться лише у твій чат." : e.v.q_channel_auto ? "Автоматичні публікації в обраний канал дозволені." : "Канал вибрано, але автоматична публікація у нього ще вимкнена. Спочатку перевір оформлення." }
        Ask { visible: e.v.q_target !== "chat"; text: e.v.q_channel_auto ? "Вимкнути автопублікацію в канал" : "Дозволити автопублікацію в канал"; icon: "clock"; ask: e.v.q_channel_auto ? "Вимкнути?" : "Публікувати в обраний канал за розкладом?"; yes:"Так"; onAgreed: e.act("q_arm",{enabled:!e.v.q_channel_auto,confirmed:true}) }
    }}
    Component { id: cQbg; Column { spacing:8; visible: e.v.q_format !== "text"
        Flow { width: parent.width; spacing:8
            Btn { text:"Завантажити власне тло";icon:"image";enabled:e.idle;onClicked:e.host.pick("q_bg_load","image") }
            Ask { text:"Прибрати власне тло";icon:"trash";ask:"Видалити тло питання?";onAgreed:e.act("q_bg_clear",{confirmed:true}) }
        }
    }}
    Component { id: cQ; Column { id: questionEditor; spacing:10
        readonly property var result: e.got.q || null
        property bool sure: false
        onResultChanged: { draft.text = result ? result.text : ""; sure=false }
        Note { text: result ? "Місце: "+result.target+(result.width ? " · "+result.width+"×"+result.height+" · "+result.style : " · текст") : "Створи попередній перегляд за поточними налаштуваннями." }
        Rectangle {
            width: parent.width; height: visible ? Math.min(410, Math.max(120, (width-24)*(result.height || 1)/Math.max(1,result.width || 1))+20) : 0
            visible: !!result && !!result.picture
            radius: Theme.r(12); color: Theme.field; clip:true
            Image { objectName:"qPreviewImage"; readonly property bool ready: status === Image.Ready; anchors.fill:parent; anchors.margins:10; fillMode:Image.PreserveAspectFit; visible:!result || result.format!=="gif"; source:visible&&result ? result.picture : ""; asynchronous:true }
            AnimatedImage { objectName:"qPreviewGif"; readonly property bool ready: status === Image.Ready; anchors.fill:parent; anchors.margins:10; fillMode:Image.PreserveAspectFit; visible:!!result&&result.format==="gif"; source:visible ? result.picture : ""; playing:visible&&backend.shown; paused:!App.visualActive; cache:false }
        }
        Area { id:draft; objectName:"qDraftText"; visible:!!result; least:84; most:150; hint:"Редагуй питання"; onEdited: questionEditor.sure=false }
        Note { text: result && result.caption ? "Підпис: "+result.caption : "" }
        Note { text: result && result.target_error ? "Потрібно налаштувати адресу: "+result.target_error : "" }
        Note { text: result && draft.text.trim()!==result.text ? "Текст змінено. Натисни «Перемалювати», щоб відправити саме цей варіант." : "" }
        Flow { width: parent.width; spacing:8
            Btn { objectName:"qPreview"; icon:"eye"; text: result ? "Інше питання" : "Згенерувати приклад"; enabled:e.idle&&!e.host.pendingWrites; onClicked:e.act("q_sample",{fresh:false},(r,h)=>{if(r.ok)h.keep("q",r)}) }
            Btn { objectName:"qRerender"; icon:"refresh"; text:"Перемалювати"; enabled:!!result&&!!draft.text.trim()&&e.idle&&!e.host.pendingWrites; onClicked:e.act("q_sample",{fresh:false,text:draft.text.trim(),genre:result.genre},(r,h)=>{if(r.ok)h.keep("q",r)}) }
            Btn { objectName:"qSend"; icon:"send"; text:"Надіслати цей варіант"; kind:"acc"; visible:!questionEditor.sure; enabled:!!result&&result.send_allowed&&e.idle&&!e.host.pendingWrites&&draft.text.trim()===result.text; onClicked:questionEditor.sure=true }
        }
        Column { visible:questionEditor.sure; width:parent.width; spacing:6
            Note { text: result ? "Надіслати саме цей варіант — "+result.target+"?" : "" }
            Row { spacing:8
                Btn { objectName:"qConfirmSend"; text:"Так, надіслати"; kind:"acc"; enabled:!!result&&e.idle&&draft.text.trim()===result.text; onClicked:{ const id=result.id; questionEditor.sure=false;e.act("q_now",{id:id,confirmed:true},(r,h)=>{if(r.ok)h.keep("q",null)}) } }
                Btn { text:"Скасувати"; onClicked:questionEditor.sure=false }
            }
        }
    } }

    Component { id: cLooks; Flow { id: lk; width: parent ? parent.width : 0; spacing: 12
        readonly property int per: Math.max(2, Math.floor((width + 12) / 212))
        Repeater { model: e.live.looks || []; LookCard { required property var modelData; m: modelData; on: e.live.look === modelData.k; width: Math.floor((lk.width - 12 * (lk.per - 1)) / lk.per); onHit: if (!on && e.idle) e.act("look", {name: m.k}) } } } }

    Component { id: cPal; Column { spacing: 9; Lab { text: "Колір" }
        Flow { width: parent.width; spacing: 8
            component Dot: Rectangle { id: dt; property color c; property string t; property bool on: false; signal hit(); width: dr.width + 24; height: 34; radius: Theme.r(9); color: on ? Theme.pick : dh.hovered ? Theme.fill : Theme.btn; border.width: 1; border.color: Theme.btnEdge
                Row { id: dr; anchors.centerIn: parent; spacing: 8; Rectangle { width: 16; height: 16; radius: Theme.r(8); color: dt.c; anchors.verticalCenter: parent.verticalCenter } Txt { text: dt.t; font.pixelSize: Theme.px(14, 13); font.family: Theme.label; font.weight: Theme.lw; font.capitalization: Theme.lcaps; color: dt.on ? Theme.pickInk : Theme.text } } HoverHandler { id: dh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: dt.hit() } }
            Dot { c: e.live.style_accent; t: "Як у стилі"; on: !e.v.own_accent; onHit: e.host.set("own_accent", false) }
            Repeater { model: e.live.presets; Dot { required property var modelData; c: modelData[Theme.dark ? 2 : 1]; t: modelData[0]; on: !!e.v.own_accent && e.live.preset === modelData[0]; onHit: e.act("preset", {name: modelData[0]}) } }
            Dot { c: e.live.accent; t: "Свій…"; on: !!e.v.own_accent && e.live.preset === "Власна"; onHit: { e.host.file = "accent"; backend.pickColor(e.live.accent) } } } } }

    Component { id: cTrash; Column { spacing: 6
        Note { visible: !e.live.trash.length; text: "Порожньо" }
        Repeater { model: e.live.trash.slice(0, 40); Rectangle { id: tr; required property var modelData; width: parent.width; height: 46; radius: Theme.r(10); color: Theme.field
            Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: ({post: "queue", ad: "ads", file: "files"})[tr.modelData.kind] || "files"; size: 17; color: Theme.muted }
            Column { x: 44; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54 - tb.width; Txt { width: parent.width; text: App.clean(tr.modelData.t); font.pixelSize: 13; font.weight: 500 } Txt { width: parent.width; text: ({post: "Пост", ad: "Реклама", file: "Файл"})[tr.modelData.kind] + " · видалено " + tr.modelData.ago + " · ще " + tr.modelData.left + " " + App.plural(tr.modelData.left, "день", "дні", "днів"); font.pixelSize: 12; color: Theme.muted } }
            Row { id: tb; anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter } spacing: 5; Btn { visible: !td.on; icon: "undo"; text: "Повернути"; enabled: e.idle; onClicked: e.act("trash_restore", {slot: tr.modelData.slot}, () => App.refresh()) } Ask { id: td; text: "Видалити"; ask: "Назавжди?"; onAgreed: e.act("trash_del", {slot: tr.modelData.slot}) } } } }
        Ask { visible: e.live.trash.length > 1; text: "Очистити кошик"; icon: "trash"; ask: "Видалити все з кошика назавжди?"; yes: "Так, видалити"; onAgreed: e.act("trash_empty") } } }

    Component { id: cDisk; Column { spacing: 10; Kv { visible: rows.length > 0; rows: e.got.disk || [] }
        Flow { width: parent.width; spacing: 8; Btn { icon: "chart"; text: e.host.doing === "disk" ? "Рахую…" : "Що скільки займає"; enabled: e.idle; onClicked: e.act("disk", {fresh: false}, (r, h) => h.keep("disk", r.rows || [])) } Btn { text: e.host.doing === "clean_now" ? "Прибираю…" : "Прибрати зараз"; tip: "Тимчасові файли, старі журнали й архів за правилами вище"; enabled: e.idle; onClicked: e.act("clean_now", {}, () => { if (e.got.disk) e.act("disk", {fresh: false}, (r, h) => h.keep("disk", r.rows || [])) }) } Btn { icon: "files"; text: "Папка програми"; onClicked: e.act("open_folder", {fresh: false}) } } } }
    Component { id: cCloud; Column { visible: !!e.v.cloud_on; spacing: 9
        Note { visible: !!e.v.cloud_on; text: (e.live.cloud.found.length ? "Знайдено: " + e.live.cloud.found.map(c => c[0]).join(", ") + ". " : "Хмарних папок не знайдено, вкажи свою. ") + (e.live.cloud.last ? "Остання копія: " + e.live.cloud.last : "") }
        Row { visible: !!e.v.cloud_on; spacing: 8; Repeater { model: e.v.cloud_dir ? [] : e.live.cloud.found; Btn { required property var modelData; text: modelData[0]; onClicked: e.host.set("cloud_dir", modelData[1]) } } Btn { text: e.host.doing === "cloud_now" ? "Копіюю…" : "Скопіювати зараз"; enabled: e.idle && !!e.v.cloud_dir; onClicked: e.act("cloud_now") } } } }

    Component { id: cAuto; Column { spacing: 12
        Note { visible: !e.live.auto.supported; text: "Автозапуск доступний лише у Windows." }
        Row { width: parent.width; visible: e.live.auto.stray.length > 0; spacing: 10; Txt { width: parent.width - strayBtn.width - 10; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.badInk; text: "У «Автозавантаженні» лежить зайва копія програми (" + e.live.auto.stray.join(", ") + "), через неї при вході у Windows з'являється помилка." } Btn { id: strayBtn; text: "Прибрати"; kind: "acc"; onClicked: e.act("stray") } }
        Item { visible: e.live.auto.supported; width: parent.width; height: Math.max(34, al.height); Column { id: al; width: parent.width - 80; spacing: 3; anchors.verticalCenter: parent.verticalCenter; Txt { text: "Запускати разом із Windows"; font.weight: 500 } Txt { width: parent.width; font.pixelSize: 12; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; text: "За 10–20 секунд після входу. Без цього після перезавантаження ПК пости не вийдуть, поки не відкриєш програму." } }
            Sw { anchors { right: parent.right; verticalCenter: parent.verticalCenter } on: e.live.auto.on; onToggled: z => e.act("autostart", {on: z}) } }
        Item { width: parent.width; height: Math.max(34, rl.height); Column { id: rl; width: parent.width - 170; spacing: 3; anchors.verticalCenter: parent.verticalCenter; Txt { text: "Перезапустити програму"; font.weight: 500 }
            Txt { width: parent.width; text: "Нова копія завантажиться у фоні, потім вікно оновиться. Розклад не збивається, а пост, який саме виходить, спершу вийде."; font.pixelSize: 12; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone } }
            Btn { anchors { right: parent.right; verticalCenter: parent.verticalCenter } icon: "refresh"; text: "Перезапустити"; onClicked: backend.restart() } }
        Row { visible: e.live.auto.supported; spacing: 10; Txt { height: 32; text: "Ярлик на робочому столі"; font.weight: 500 } Drop { id: sp; property string pick: "queue"; value: pick; items: App.info.pages.map(p => ({k: p.key, t: p.name})); onPicked: k => pick = k } Btn { text: "Створити"; enabled: e.idle; onClicked: e.act("shortcut", {page: sp.pick}) } } } }

    Component { id: cPin; Column { spacing: 9
        Res { rows: e.live.pin ? [["ok", "PIN поставлено", "програма питає його під час запуску"]] : [] }
        Row { visible: e.live.pin; spacing: 8; Field { id: p0; width: 170; secret: true; hint: "Поточний PIN"; onAccepted: po.clicked() } Btn { id: po; kind: "red"; text: "Зняти PIN"; enabled: e.idle && !!p0.text; onClicked: { e.act("pin_off", {cur: p0.text}); p0.text = "" } } }
        Row { visible: !e.live.pin; spacing: 8; Field { id: p1; width: 200; secret: true; hint: "Новий PIN (4–12 цифр)"; onAccepted: p2.input.forceActiveFocus() } Field { id: p2; width: 140; secret: true; hint: "Ще раз"; onAccepted: pb.clicked() } Btn { id: pb; kind: "acc"; text: "Поставити"; enabled: e.idle && !!p1.text && !!p2.text; onClicked: e.act("pin_set", {p1: p1.text, p2: p2.text}, (r, h) => { p1.text = ""; p2.text = "" }) } } } }

    Component { id: cCheck; Column { spacing: 12
        Flow { width: parent.width; spacing: 8; Btn { kind: "acc"; text: e.host.doing === "selfcheck" ? "Перевіряю… до пів хвилини" : "Перевірити все"; enabled: e.idle; onClicked: e.act("selfcheck", {fresh: false}, (r, h) => { const o = {bad: 0, warn: 1, ok: 2}; h.keep("check", (r.results || []).sort((a, b) => o[a[0]] - o[b[0]])) }) }
            Btn { text: "Виправити, що можна"; tip: "Папки, тимчасові файли, зайва копія з автозавантаження, планувальник"; enabled: e.idle; onClicked: e.act("fix_all", {}, (r, h) => h.keep("fixed", r.fixed || [])) } Btn { icon: "chart"; text: "Ресурси"; enabled: e.idle; onClicked: e.act("resources", {fresh: false}, (r, h) => h.keep("res", r.rows || [])) } }
        Res { rows: !e.got.fixed ? [] : e.got.fixed.length ? e.got.fixed.map(f => [f[0] ? "ok" : "warn", f[0] ? "Виправлено" : "Потрібна твоя дія", f[1]]) : [["ok", "Нічого виправляти", ""]] }
        Kv { visible: rows.length > 0; rows: (e.got.res || []).map(r => [r[0], r[1] + (r[2] ? " · " + r[2] : "")]) }
        Res { rows: e.got.check || [] } } }

    Component { id: cUpd; Column { id: up; spacing: 10; readonly property var u: e.got.upd || null; property var on: null; property bool asking: false
        function look(op) { asking = op === "check"; App.call("up", {op: op}, r => { asking = false; if (r.cur !== undefined) on = r }) } Component.onCompleted: look("state")
        Kv { visible: !!up.on; first: 150; rows: !up.on ? [] : [["Встановлена версія", up.on.cur], ["Остання перевірка", up.on.checked || "ще не було"]].concat(up.on.new ? [["Є новіша", up.on.new.version]] : []) }
        Row { spacing: 8; Btn { visible: !!App.info.upd; kind: "acc"; text: "Що нового й оновити"; onClicked: App.askUpdate() } Btn { icon: "refresh"; kind: App.info.upd ? "solid" : "acc"; enabled: !up.asking; text: up.asking ? "Перевіряю…" : "Перевірити зараз"; onClicked: up.look("check") } }
        Lab { text: "Оновити з файлу" }
        Flow { width: parent.width; spacing: 8; Btn { icon: "files"; text: "Обрати архів (.zip)"; enabled: e.idle; onClicked: e.host.pick("zip", "zip") } Ask { visible: !!e.live.upd_last; text: "Відкотити останнє"; ask: "Повернути попередні версії файлів?"; onAgreed: e.act("upd_back") } }
        Note { visible: !!up.u; color: Theme.text; text: !up.u ? "" : "Буде замінено файлів: " + up.u.replace.length + (up.u.replace.length ? " (" + up.u.replace.slice(0, 6).join(", ") + (up.u.replace.length > 6 ? " …" : "") + ")" : "") + (up.u.add.length ? "\nНових: " + up.u.add.length + " (" + up.u.add.slice(0, 6).join(", ") + (up.u.add.length > 6 ? " …" : "") + ")" : "") + (up.u.skipped ? "\nПропущено сторонніх: " + up.u.skipped : "") }
        Row { visible: !!up.u; spacing: 8; Btn { kind: "acc"; text: "Оновити"; enabled: e.idle; onClicked: { const p = e.got.zip; e.host.keep("upd", null); e.act("upd_apply", {paths: p}) } } Btn { text: "Скасувати"; onClicked: e.host.keep("upd", null) } }
        Note { visible: !!e.live.upd_last; text: e.live.upd_last ? "Останнє оновлення: " + e.live.upd_last.slot.replace("_", " ").replace(/-(\d\d)-(\d\d)$/, ":$1") + " · файлів: " + e.live.upd_last.n : "" } } }

    Component { id: cBack; Column { id: bk; spacing: 9
        Lab { text: "Налаштування у файл (без токена й каналу)" }
        Row { spacing: 8; Btn { icon: "save"; text: "Зберегти у файл"; enabled: e.idle; onClicked: e.act("export") } Btn { visible: !imp.on; text: "Відновити з файлу"; enabled: e.idle; onClicked: e.host.pick("json", "json") } }
        Lab { visible: e.live.daily.length > 0; text: "Щоденні копії (програма робить їх сама)" }
        Flow { width: parent.width; visible: e.live.daily.length > 0; spacing: 8; Drop { id: dd; property string pick: e.live.daily.length ? e.live.daily[0][1] : ""; value: pick; items: e.live.daily.map(d => ({k: d[1], t: d[0]})); onPicked: k => pick = k } Ask { id: imp; text: "Відновити цей день"; ask: "Замінити поточні налаштування?"; onAgreed: e.act("daily_restore", {path: dd.pick}, (r, h) => h.load()) } }
        Lab { text: "Повна копія: налаштування, реклама й обкладинка одним архівом" }
        Row { spacing: 10; Sw { id: sc; anchors.verticalCenter: parent.verticalCenter; on: false; onToggled: z => on = z } Txt { height: 32; text: "з токеном і ключами Telegram"; font.pixelSize: 13 } Field { id: pw; width: 210; secret: true; hint: sc.on ? "Пароль (дуже раджу)" : "Пароль (необов'язково)" } }
        Row { spacing: 8; Btn { icon: "save"; text: e.host.doing === "full_backup" ? "Збираю…" : "Зробити копію"; enabled: e.idle; onClicked: e.act("full_backup", {secrets: sc.on, pw: pw.text}, (r, h) => { if (r.ok) pw.text = "" }) } Btn { text: "Відновити повну"; enabled: e.idle; onClicked: e.host.pick("backup", "backup") } }
        Rectangle { visible: !!e.got.full; width: parent.width; height: 100; radius: Theme.r(11); color: Theme.field; Column { x: 14; y: 12; width: parent.width - 28; spacing: 10; Txt { width: parent.width; font.pixelSize: 13; text: "Відновити з «" + (e.got.full ? e.got.full[0].split(/[\\/]/).pop() : "") + "»? Поточні налаштування заміняться." }
            Row { spacing: 8; Field { id: fp; width: 190; secret: true; hint: "Пароль, якщо був" } Btn { kind: "acc"; text: "Відновити"; onClicked: { const p = e.got.full; e.act("full_restore", {paths: p, pw: fp.text}, (r, h) => { if (r.ok) { h.keep("full", null); h.load() } fp.text = "" }) } } Btn { text: "Скасувати"; onClicked: e.host.keep("full", null) } } } }
        Note { text: "Файл копії з'явиться в папці програми. Пароль ніде не зберігається." }
        Ask { text: "Скинути всі налаштування"; ask: "Скинути ВСІ налаштування до стандартних?"; yes: "Так, скинути"; onAgreed: e.act("reset_all", {}, (r, h) => h.load()) } } }

    Component { id: cMove; Note { color: Theme.text2; lineHeight: 1.45; text: "1. Відкрий «Копіювання й відновлення» й зроби повну копію з токеном і паролем.\n2. Скопіюй усю папку програми на флешку чи в хмару. Папку done можна не брати.\n3. На новому ПК: запусти MusicLF-PC.exe, відкрий «Налаштування → Файли й копії → Резервні копії». Натисни «Відновити повну» й введи пароль.\n4. Тут програму після переїзду закрий, щоб два ПК не публікували одне й те саме." } }
}
