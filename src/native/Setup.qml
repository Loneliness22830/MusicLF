import QtQuick

// Майстер першого запуску: дані для роботи програми вводяться один раз. only: "tg" — лише вхід у Telegram-акаунт
Rectangle {
    id: w
    property string only
    property var s: null                    // стан від onboarding.py
    property string step                    // hello, bot, channel, tg, chat, plan
    property bool busy: false
    property string err
    property bool canForce: false
    property string title                   // назва каналу — для підпису
    property string tgName
    property string code                    // код прив'язки чату, з яким відкрили бота
    signal gone()
    readonly property var steps: only ? [["tg", "Telegram-акаунт"]] : [["bot", "Бот"], ["channel", "Канал"], ["tg", "Telegram-акаунт"], ["chat", "Чат із ботом"], ["plan", "Розклад"]]
    readonly property int at: steps.findIndex(x => x[0] === step)
    function call(op, data, done) {
        err = ""; canForce = false; busy = true
        App.call("ob", Object.assign({op: op}, data || {}), r => { busy = false; if (r.times) s = r; if (r.ok === false) { err = r.why || "Не вдалося. Спробуй ще раз."; canForce = !!r.force; return } if (r.warn) App.toast(r.warn, "warn"); if (done) done(r) })
    }
    function to(k) { err = ""; canForce = false; step = k }
    function next() { if (only) { gone(); return } const i = at + 1; if (i < steps.length) to(steps[i][0]) }
    function leave() { call(only ? "tg_cancel" : "skip", {}, () => gone()) }
    color: Theme.bg; focus: true
    Backdrop { anchors.fill: parent }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true }
    Component.onCompleted: App.call("ob", {op: "state"}, r => { s = r; step = only || (r.saved && !r.bot ? "hello" : r.bot ? "channel" : "bot") })
    // чат: чекаємо, поки людина натисне «Старт» у боті
    Timer { interval: 1500; repeat: true; running: w.step === "chat" && !!w.s && !w.s.chat; onTriggered: App.call("ob", {op: "state"}, r => { if (r.times) w.s = r }) }

    component H: Txt { width: parent ? parent.width : 0; font.pixelSize: Theme.px(28, 24); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
    component P: Txt { width: parent ? parent.width : 0; font.pixelSize: 14; color: Theme.text2; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.3 }
    component Lab: Txt { font.pixelSize: 13; font.weight: 600; color: Theme.text2 }
    component Num: Row { property string n; property string t; width: parent ? parent.width : 0; spacing: 12
        Rectangle { width: 24; height: 24; radius: Theme.r(12); color: Theme.accent; Txt { anchors.centerIn: parent; color: Theme.on; text: parent.parent.n; font.pixelSize: 12; font.weight: 700; elide: Text.ElideNone } }
        Txt { width: parent.width - 36; topPadding: 2; text: parent.t; font.pixelSize: 14; color: Theme.text2; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25 } }
    component Good: Row { property string t; spacing: 10; Rectangle { width: 24; height: 24; radius: Theme.r(12); color: Theme.accent; Icon { anchors.centerIn: parent; name: "check"; size: 14; weight: 2.4; color: Theme.goodInk } } Txt { height: 24; text: parent.t; font.weight: 600; elide: Text.ElideNone } }

    Item {
        id: box
        anchors.centerIn: parent; width: Math.min(920, parent.width - 48); height: Math.min(600, parent.height - 48)
        Card { anchors.fill: parent; radius: Theme.r(20); from: Theme.pop }

        // ліворуч: кроки
        Item { id: side; width: 250; height: parent.height
            Rectangle { x: 28; y: 30; width: 44; height: 44; radius: Theme.r(13); color: Theme.accent; clip: true; Image { anchors.fill: parent; source: backend.iconUrl; sourceSize { width: 88; height: 88 } } }
            Txt { x: 28; y: 88; text: "Music L.F."; font.pixelSize: Theme.px(22, 19); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
            Txt { x: 28; y: 114; width: 200; text: w.only ? "Вхід" : "Перше налаштування"; font.pixelSize: 13; color: Theme.muted }
            Column { x: 28; y: 168; spacing: 20; visible: !w.only
                Repeater { model: w.steps; Row { required property var modelData; required property int index; readonly property bool past: w.at > index; readonly property bool now: w.at === index; spacing: 12
                    Rectangle { width: 26; height: 26; radius: Theme.r(13); color: parent.now ? Theme.accent : parent.past ? Theme.a(Theme.goodInk, .16) : Theme.fill; Icon { visible: parent.parent.past; anchors.centerIn: parent; name: "check"; size: 14; weight: 2.4; color: Theme.goodInk } Txt { visible: !parent.parent.past; anchors.centerIn: parent; text: index + 1; font.pixelSize: 12; font.weight: 700; color: parent.parent.now ? Theme.on : Theme.muted; elide: Text.ElideNone } }
                    Txt { height: 26; text: modelData[1]; font.weight: parent.now ? 600 : 500; color: parent.now ? Theme.text : parent.past ? Theme.text2 : Theme.muted; elide: Text.ElideNone } } } }
            Txt { x: 28; anchors { bottom: parent.bottom; bottomMargin: 26 } width: 200; visible: !w.only; text: "Дані вводяться один раз. Програма запам'ятає їх для цього комп'ютера в зашифрованому вигляді."; font.pixelSize: 12; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.3 }
            Rectangle { x: parent.width; width: 1; height: parent.height; color: Theme.line } }

        // праворуч: поточний крок
        Item { id: main; x: 251; width: parent.width - x; height: parent.height
            Loader { id: ld; x: 40; y: 40; width: parent.width - 80; active: !!w.s && !!w.step; sourceComponent: ({hello: cHello, bot: cBot, channel: cChannel, tg: cTg, chat: cChat, plan: cPlan})[w.step] || null
                onLoaded: { opacity = 0; fade.restart(); if (item.first) item.first.forceActiveFocus() } NumberAnimation { id: fade; target: ld; property: "opacity"; to: 1; duration: Theme.motion ? 200 : 0 } }
            Row { x: 40; anchors { bottom: parent.bottom; bottomMargin: 76 } spacing: 9; visible: !!w.err; Icon { y: 1; name: "alert"; size: 17; color: Theme.badInk } Txt { width: main.width - 110; text: w.err; font.pixelSize: 13; color: Theme.badInk; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.2 } }
            Btn { x: 28; anchors { bottom: parent.bottom; bottomMargin: 26 } implicitHeight: 38; kind: "ghost"; text: w.only ? "Скасувати" : "Налаштую пізніше"; enabled: !w.busy; onClicked: w.leave() }
            Row { anchors { right: parent.right; rightMargin: 40; bottom: parent.bottom; bottomMargin: 26 } spacing: 9
                Spin { visible: w.busy; scale: .7; anchors.verticalCenter: parent.verticalCenter }
                Btn { visible: w.at > 0; text: "Назад"; implicitHeight: 38; enabled: !w.busy; onClicked: w.to(w.steps[w.at - 1][0]) }
                Btn { visible: !!ld.item && !!ld.item.skip; text: ld.item && ld.item.skip ? ld.item.skip : ""; implicitHeight: 38; enabled: !w.busy; onClicked: ld.item.pass() }
                Btn { visible: !!ld.item && !!ld.item.ok; kind: "acc"; implicitHeight: 38; pad: 20; text: ld.item && ld.item.ok ? ld.item.ok : ""; enabled: !w.busy && !!ld.item && ld.item.ready; onClicked: ld.item.go() } } }
    }

    // дані вже вводили на цьому комп'ютері
    Component { id: cHello; Column { spacing: 18; readonly property var first: null; readonly property string ok: "Використати їх"; readonly property bool ready: true; readonly property string skip: "Ввести інші"
        function go() { w.call("use", {}, () => { App.toast("Дані на місці, можна працювати", ""); w.gone() }) } function pass() { w.to("bot") }
        H { text: "Дані вже є" } P { text: "На цьому комп'ютері вже налаштовували Music L.F. Можна взяти ті самі дані, вводити нічого не треба." }
        Rectangle { width: parent.width; height: kc.height + 32; radius: Theme.r(13); color: Theme.field; Column { id: kc; x: 18; y: 16; spacing: 10
            Repeater { model: w.s && w.s.saved ? [["Бот", w.s.saved.bot ? "@" + w.s.saved.bot : "збережено"], ["Канал", w.s.saved.channel], ["Telegram-акаунт", w.s.saved.tg ? w.s.saved.tg_name || "вхід збережено" : "без входу"], ["Чат із ботом", w.s.saved.chat ? "прив'язано" : "не прив'язано"]] : []; Row { required property var modelData; Txt { width: 160; text: modelData[0]; color: Theme.muted; font.pixelSize: 14 } Txt { text: modelData[1]; font.weight: 600; font.pixelSize: 14; elide: Text.ElideNone } } } } } } }

    Component { id: cBot; Column { spacing: 16; readonly property var first: tk.input; readonly property string ok: "Далі"; readonly property bool ready: !!tk.text.trim() || !!w.s.bot; readonly property string skip: ""
        function go() { w.call("bot", {token: tk.text}, () => { tk.text = ""; w.next() }) }
        H { text: "Бот, який публікує" } P { text: "Пости в канал надсилає твій бот. Створити його можна за хвилину." }
        Num { n: "1"; t: "Відкрий @BotFather у Telegram і натисни «Старт»." } Num { n: "2"; t: "Надішли /newbot і вигадай боту назву." } Num { n: "3"; t: "Скопіюй токен (довгий рядок із двокрапкою) і встав сюди." }
        Btn { icon: "out"; text: "Відкрити @BotFather"; onClicked: backend.web("https://t.me/BotFather") }
        Column { width: parent.width; spacing: 7; topPadding: 4; Lab { text: "Токен бота" }
            Row { width: parent.width; spacing: 8; Field { id: tk; width: parent.width - pb.width - 8; implicitHeight: 40; secret: true; hint: w.s.bot ? "Токен уже збережено. Встав новий, щоб замінити" : "123456789:AAH…"; onAccepted: if (ready) go() } Btn { id: pb; implicitHeight: 40; text: "Вставити"; onClicked: tk.text = backend.pasteText() } } } } }

    Component { id: cChannel; Column { spacing: 16; readonly property var first: ch.input; readonly property string ok: "Перевірити й далі"; readonly property bool ready: !!ch.text.trim(); readonly property string skip: w.canForce ? "Далі без перевірки" : ""
        function send(force) { w.call("channel", {channel: ch.text, force: force}, r => { w.title = r.title || ""; w.next() }) } function go() { send(false) } function pass() { send(true) }
        H { text: "Куди публікувати" } P { text: "Бот має бути адміністратором каналу з правом публікувати повідомлення." }
        Num { n: "1"; t: w.s.name ? "Натисни кнопку й обери свій канал: Telegram сам запропонує потрібні права." : "У Telegram відкрий канал → Адміністратори → додай свого бота." }
        Btn { visible: !!w.s.name; icon: "out"; text: "Додати @" + w.s.name + " у канал"; onClicked: backend.web("https://t.me/" + w.s.name + "?startchannel&admin=post_messages+edit_messages+delete_messages+pin_messages") }
        Num { n: "2"; t: "Впиши адресу каналу. Для приватного потрібен його числовий ID, він починається з -100." }
        Column { width: parent.width; spacing: 7; topPadding: 4; Lab { text: "Канал" } Field { id: ch; width: parent.width; implicitHeight: 40; Component.onCompleted: text = w.s.channel; hint: "@мій_канал або t.me/мій_канал"; onAccepted: if (ready) go() } } } }

    Component { id: cTg; Column { id: tg; spacing: 14; property string stage: w.tgName || (w.s.tg && !w.only) ? "done" : w.s.login || "keys"
        readonly property var first: stage === "keys" ? ai.input : null
        readonly property string ok: stage === "keys" ? "Надіслати код" : stage === "done" ? "Далі" : "Увійти"; readonly property string skip: stage === "done" || w.only ? "" : "Пропустити"
        readonly property bool ready: stage === "keys" ? !!ai.text.trim() && !!ah.text.trim() && !!ph.text.trim() : stage === "code" ? cd.text.trim().length > 3 : stage === "password" ? !!pw.text : true
        function pass() { App.call("ob", {op: "tg_cancel"}); w.next() }
        function fin(r) { cd.text = ""; pw.text = ""; if (r.who) { w.tgName = r.who; stage = "done"; if (w.only) { App.toast("Вхід виконано: " + r.who, ""); w.gone() } } else stage = r.login || "keys" }
        function go() { if (stage === "keys") w.call("tg_start", {api_id: ai.text, api_hash: ah.text, phone: ph.text}, r => { stage = "code"; cd.input.forceActiveFocus() }); else if (stage === "code") w.call("tg_code", {code: cd.text}, r => { fin(r); if (stage === "password") pw.input.forceActiveFocus() }); else if (stage === "password") w.call("tg_pass", {password: pw.text}, fin); else w.next() }
        H { text: "Telegram-акаунт" }
        P { text: "Необов'язково. Потрібен для відкладених постів (вони виходять навіть із вимкненим ПК), переглядів і відео понад 50 МБ." }
        Column { visible: tg.stage === "keys"; width: parent.width; spacing: 14
            Num { n: "1"; t: "Відкрий my.telegram.org, увійди за номером і обери «API development tools». Назва застосунку може бути будь-яка." }
            Btn { icon: "out"; text: "Відкрити my.telegram.org"; onClicked: backend.web("https://my.telegram.org/apps") }
            Num { n: "2"; t: "Скопіюй звідти api_id та api_hash і впиши свій номер." }
            Row { width: parent.width; spacing: 10
                Column { width: 130; spacing: 7; Lab { text: "API ID" } Field { id: ai; width: parent.width; implicitHeight: 40; hint: "1234567"; onAccepted: ah.input.forceActiveFocus() } }
                Column { width: parent.width - 140; spacing: 7; Lab { text: "API hash" } Field { id: ah; width: parent.width; implicitHeight: 40; secret: true; hint: "32 символи"; onAccepted: ph.input.forceActiveFocus() } } }
            Column { width: 260; spacing: 7; Lab { text: "Телефон" } Field { id: ph; width: parent.width; implicitHeight: 40; hint: "+380…"; onAccepted: if (tg.ready) tg.go() } } }
        Column { visible: tg.stage === "code"; width: parent.width; spacing: 14
            P { text: "Код прийшов у Telegram, у чат «Telegram». Впиши його тільки тут, нікому не пересилай." }
            Column { width: 220; spacing: 7; Lab { text: "Код" } Field { id: cd; width: parent.width; implicitHeight: 46; input.font.pixelSize: Theme.px(23, 20); input.font.family: Theme.head; input.font.weight: Theme.hw; hint: "12345"; onAccepted: if (tg.ready) tg.go() } }
            Btn { kind: "ghost"; text: "Інший номер або новий код"; onClicked: { App.call("ob", {op: "tg_cancel"}); w.err = ""; tg.stage = "keys" } } }
        Column { visible: tg.stage === "password"; width: parent.width; spacing: 14
            P { text: "В акаунті ввімкнено двоетапну перевірку, тож потрібен ще твій пароль Telegram. Програма його не зберігає." }
            Column { width: 300; spacing: 7; Lab { text: "Пароль" } Field { id: pw; width: parent.width; implicitHeight: 40; secret: true; onAccepted: if (tg.ready) tg.go() } } }
        Good { visible: tg.stage === "done"; t: w.tgName ? "Вхід виконано: " + w.tgName : "Вхід уже виконано" } } }

    Component { id: cChat; Column { spacing: 16; readonly property var first: null; readonly property string ok: w.s.chat ? "Далі" : ""; readonly property bool ready: true; readonly property string skip: w.s.chat ? "" : "Пропустити"
        function go() { w.next() } function pass() { w.next() }
        H { text: "Чат із ботом" } P { text: "Необов'язково. Бот писатиме тобі, коли пост вийшов або щось не так, і прийматиме від тебе пісні й відео." }
        Column { visible: !w.s.chat; width: parent.width; spacing: 16
            Num { n: "1"; t: "Відкрий свого бота й натисни «Старт»." }
            Btn { visible: !!w.s.name; icon: "out"; kind: "acc"; text: "Відкрити @" + w.s.name; onClicked: backend.web("https://t.me/" + w.s.name + "?start=" + w.s.code) }
            Num { n: "2"; t: "Якщо кнопка не спрацювала, надішли боту:" }
            Row { spacing: 8; Rectangle { width: pc.implicitWidth + 28; height: 36; radius: Theme.r(9); color: Theme.field; Txt { id: pc; anchors.centerIn: parent; text: "/start " + w.s.code; font.weight: 600; elide: Text.ElideNone } } Btn { icon: "copy"; implicitHeight: 36; tip: "Скопіювати"; onClicked: { backend.copy("/start " + w.s.code); App.toast("Скопійовано", "") } } }
            Row { spacing: 10; Spin { scale: .7 } Txt { height: 28; text: "Чекаю на «Старт»…"; color: Theme.muted; font.pixelSize: 13 } } }
        Good { visible: w.s.chat; t: "Бот тебе впізнав" } } }

    Component { id: cPlan; Column { id: pl; spacing: 18; property var times: w.s.times; property string per: w.s.per; readonly property var first: null; readonly property string ok: "Готово"; readonly property bool ready: times.length > 0; readonly property string skip: ""
        function go() { w.call("finish", {times: times, per: per, sig: sg.text}, () => { App.toast("Усе готово", ""); w.gone() }) }
        H { text: "Розклад і підпис" } P { text: "Це початкові значення. Для кожного поста їх можна змінити." }
        Column { width: parent.width; spacing: 9; Lab { text: "О котрій виходять пости" } Times { width: parent.width; value: pl.times; onChanged: l => pl.times = l } }
        Column { spacing: 9; Lab { text: "Що в пості" } Row { spacing: 7; Repeater { model: [["8d", "Пісня + 8D"], ["1", "1 пісня"], ["2", "2 пісні"]]; Pick { required property var modelData; text: modelData[1]; on: pl.per === modelData[0]; onClicked: pl.per = modelData[0] } } } }
        Column { width: parent.width; spacing: 9; Lab { text: "Підпис під піснями (з посиланням на канал)" } Field { id: sg; width: 320; implicitHeight: 40; hint: "Назва каналу"; Component.onCompleted: text = w.title || w.s.sig || "" } } } }
}
