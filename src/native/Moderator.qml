import QtQuick

Item {
    id: m
    objectName: "moderatorPage"
    property var st: ({items: [], pending: 0})
    property bool busy: false
    property bool loaded: false
    property string view: "journal"
    property string filt: "pending"
    property string selected: ""
    property var confirm: null
    property bool autoMode: false
    readonly property var event: st.items.find(x => x.id === selected) || null
    readonly property var rows: st.items.filter(x => filt === "all" || x.status === "pending")
    function take(r, op) {
        busy = false
        if (!r.ok) return
        st = r
        if (!loaded || op === "connect" || op === "settings") {
            group.text = r.chat_id || ""; words.text = r.words; domains.text = r.domains; autoMode = r.auto
        }
        if (!loaded && !r.configured) view = "settings"
        loaded = true
        if (op === "connect") token.text = ""
        if (!event || !rows.some(x => x.id === selected)) selected = rows.length ? rows[0].id : ""
        if (op && op !== "state") App.toast(op === "diagnose" ? "Перевірку виконано" : op === "test" ? "Тест надіслано до чату" : "Налаштування / дія збережені", "")
    }
    function request(op, values) {
        if (busy) return
        busy = true
        App.call("md", Object.assign({op: op}, values || {}), r => take(r, op))
    }
    function ask(op, label, values) {
        if (busy) return
        confirm = {op: op, label: label, fields: Object.assign({}, values || {}, {confirmed: true})}
    }
    function sanction(op, label) {
        if (event) ask(op, label + "\nУчасник: " + event.user + " · " + event.reasons.join("; "), {id: event.id})
    }
    function status(k) {
        return ({pending:"На розгляді", auto_deleted:"Автовидалено", deleted:"Видалено", warned:"Попереджено", muted:"Мут 1 год", banned:"Заблоковано", dismissed:"Пропущено", unbanned:"Розблоковано"})[k] || k
    }
    Component.onCompleted: request("state")
    Timer { interval: 5000; repeat: true; running: backend.shown && m.loaded; onTriggered: if (!m.busy && !m.confirm) m.request("state") }
    Head {
        x: 34; y: 26; width: parent.width - 68
        title: "Модерація"
        sub: (m.st.configured ? "@" + m.st.username + " · " + m.st.chat_title + " · " : "") + (m.st.state || "Завантаження…")
        Btn { text: "Правила"; icon: "out"; onClicked: backend.web("https://telegra.ph/Music-LF--Pravila-kanalu-01-01") }
        Btn { objectName: "modToggle"; text: m.st.enabled ? "Зупинити" : "Запустити"; icon: m.st.enabled ? "pause" : "play"; kind: m.st.enabled ? "red" : "acc"; enabled: !!m.st.configured && !m.busy; onClicked: m.ask(m.st.enabled ? "disable" : "enable", m.st.enabled ? "Зупинити моніторинг коментарів?" : "Запустити бота лише в чаті «" + m.st.chat_title + "»?") }
    }
    Seg {
        id: views
        x: 34; y: 107; cell: 35; value: m.view
        items: [{k:"journal", t:"Журнал (" + (m.st.pending || 0) + ")", icon:"list"},{k:"settings",t:"Налаштування",icon:"settings"}]
        onPicked: k => m.view = k
    }
    Txt { x: views.x + views.width + 13; y: 107; height: 36; width: Math.max(0, parent.width - x - 34)
        text: m.st.error ? m.st.error : ("Отримано: " + (m.st.received || 0) + " · " + (m.st.last ? "зв’язок " + m.st.last.slice(11) : "очікування зв’язку"))
        color: m.st.error ? Theme.badInk : Theme.muted; font.pixelSize: 12; visible: !!m.st.configured
    }
    Card {
        id: journal; x: 34; y: 154; width: parent.width - 68; height: parent.height - y - 24; radius: Theme.r(16); visible: m.view === "journal"
        Item {
            id: sidebar; x: 12; y: 12; width: Math.max(230, Math.min(journal.width * .4, 330)); height: journal.height - 24
            Seg { value: m.filt; cell: 31; items: [{k:"pending",t:"На розгляді"},{k:"all",t:"Усі"}]; onPicked: k => {m.filt=k; m.selected=m.rows.length ? m.rows[0].id : ""} }
            ListView {
                id: events; y: 43; width: parent.width; height: parent.height - y; clip: true; spacing: 5; model: m.rows
                delegate: Rectangle {
                    id: row; required property var modelData; width: events.width; height: 72; radius: Theme.r(9)
                    color: m.selected === modelData.id ? Theme.mix(Theme.card,Theme.accent,Theme.selK) : hover.hovered ? Theme.fill : "transparent"
                    Txt { x: 9; y: 6; width: parent.width-18; height: 22; text: row.modelData.user + " · " + m.status(row.modelData.status); font.weight: 600; font.pixelSize: 13 }
                    Txt { x: 9; y: 30; width: parent.width-18; height: 20; text: row.modelData.reasons.join("; "); color: Theme.muted; font.pixelSize: 12 }
                    Txt { x: 9; y: 51; width: parent.width-18; text: row.modelData.when.replace("T"," "); color: Theme.muted; font.pixelSize: 11 }
                    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: m.selected = row.modelData.id }
                }
            }
            Txt { visible: !m.rows.length; anchors.centerIn: events; color: Theme.muted; text: "Порушень немає" }
        }
        Rectangle { x: sidebar.x + sidebar.width + 10; y: 12; width: 1; height: journal.height - 24; color: Theme.line }
        Flickable {
            id: details; x: sidebar.x + sidebar.width + 22; y: 12; width: journal.width - x - 11; height: journal.height - 24; clip: true; contentHeight: detailCol.height
            Column {
                id: detailCol; width: details.width; spacing: 10; visible: !!m.event
                Txt { width: parent.width; text: m.event ? m.event.user + " · " + m.status(m.event.status) : ""; font.pixelSize: 21; font.weight: 600; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt { width: parent.width; text: m.event ? m.event.reasons.join("\n") : ""; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Rectangle { width: parent.width; height: excerpt.height + 22; radius: Theme.r(10); color: Theme.field; border.color: Theme.line
                    TextEdit { id: excerpt; x: 11; y: 11; width: parent.width-22; text: m.event ? m.event.text : ""; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; readOnly: true; selectByMouse: true; font.pixelSize: 14; color: Theme.text }
                }
                Flow { width: parent.width; spacing: 7; visible: !!m.event && m.event.status === "pending"
                    Btn { objectName:"modDismiss"; text: "Пропустити"; icon: "check"; enabled: !m.busy; onClicked: m.sanction("dismiss","Позначити запис як дозволений?") }
                    Btn { objectName:"modWarn"; text: "Попередити"; icon: "alert"; enabled: !m.busy; onClicked: m.sanction("warn","Надіслати попередження з правилами?") }
                    Btn { objectName:"modDelete"; text: "Видалити"; icon: "trash"; kind: "red"; enabled: !m.busy; onClicked: m.sanction("delete","Видалити це повідомлення з коментарів?") }
                    Btn { text: "Мут 1 год"; icon: "mute"; kind: "red"; enabled: !m.busy && !!m.st.can_restrict; onClicked: m.sanction("mute","Обмежити можливість писати на одну годину?") }
                    Btn { text: "Блокувати"; icon: "lock"; kind: "redfill"; enabled: !m.busy && !!m.st.can_restrict; onClicked: m.sanction("ban","Заблокувати цього учасника? Telegram також може видалити його попередні повідомлення.") }
                }
                Btn { text:"Розблокувати"; visible: !!m.event && m.event.status === "banned"; icon:"undo"; enabled: !m.busy; onClicked: m.sanction("unban","Зняти блокування цього учасника?") }
            }
            Column { visible: !m.event; anchors.centerIn: parent; spacing: 6
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "shield"; size: 48; color: Theme.muted }
                Txt { text: "Обери запис журналу"; color: Theme.muted }
            }
        }
    }
    Flickable {
        id: settings; x: 34; y: 154; width: parent.width - 68; height: parent.height - y - 24; visible: m.view === "settings"; clip: true; contentHeight: configCol.height; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: configCol; width: parent.width; spacing: 14
            Panel { title: "Підключення"; note: m.st.configured ? "Підключено" : "Не налаштовано"
                Txt { width: parent.width; text: "Створи окремого бота через @BotFather. Додай його адміністратором тільки до чату коментарів: право видаляти повідомлення, за бажанням — обмежувати учасників. Не використовуй токен основного бота."; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
                Btn { text: "Відкрити @BotFather"; icon: "out"; onClicked: backend.web("https://t.me/BotFather") }
                Field { id: token; objectName:"modToken"; width: parent.width; height: 37; secret: true; hint: m.st.configured ? "Новий токен (порожньо — залишити поточний)" : "Токен окремого бота"; icon: "lock" }
                Field { id: group; objectName:"modGroup"; width: parent.width; height: 37; hint: "ID чату -100… (порожньо — визначити автоматично)"; icon: "link" }
                Btn { objectName:"modConnect"; text: "Перевірити й підключити"; icon: "check"; kind: "acc"; enabled: !m.busy && (!!token.text.trim() || !!m.st.configured); onClicked: m.ask("connect","Перевірити нового бота та прив'язаний чат? Моніторинг буде вимкнений до запуску.", {token:token.text.trim(), group:group.text.trim()}) }
                Txt { width: parent.width; text: m.st.configured ? "Чат: " + m.st.chat_title + "  ·  " + m.st.chat_id + "\nПрава обмеження учасників: " + (m.st.can_restrict ? "є" : "немає") : "Налаштування не передають токен у GitHub або журнал."; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.muted; font.pixelSize: 12 }
            }
            Panel { title: "Діагностика"; note: m.st.worker ? "Служба активна" : "Служба не запущена"
                Txt { width: parent.width; text: "Останній успішний запит: " + (m.st.last || "ще немає") + "\nОтримано повідомлень чату: " + (m.st.received || 0) + "\nОстаннє повідомлення: " + (m.st.last_message || "ще немає") + "\nОстання відповідь: " + (m.st.sent || "ще немає"); wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.muted }
                Txt { width: parent.width; visible: !!m.st.error; text: m.st.error || ""; color: Theme.badInk; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt { width: parent.width; visible: !!m.st.diagnosis; text: m.st.diagnosis || ""; color: Theme.link; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Flow { width: parent.width; spacing: 6
                    Btn { objectName:"modDiagnose"; text: "Перевірити з'єднання"; icon: "refresh"; enabled: !!m.st.configured && !m.busy; onClicked: m.request("diagnose") }
                    Btn { objectName:"modTest"; text: "Тест у чат"; icon: "send"; enabled: !!m.st.configured && !m.busy; onClicked: m.ask("test","Надіслати одне тестове повідомлення в чат «" + m.st.chat_title + "»?") }
                }
                Txt { width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.muted; font.pixelSize: 12; text: "Напиши /ping або /rules@" + (m.st.username || "назва_бота") + " саме в коментарях. Команди працюють і від імені каналу; звичайні повідомлення адміністратора навмисно не караються." }
            }
            Panel { title: "Фільтри та режим"
                Txt { width: parent.width; color: Theme.muted; text: "За замовчуванням бот лише записує підозрілі коментарі. Навіть із ввімкненим автовидаленням, образи й підозрілі посилання залишаються на ручний розгляд; автоматично видаляється тільки нещодавній повторюваний спам із зовнішнім посиланням."; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
                Sw { objectName:"modAuto"; text: "Видаляти очевидний повторюваний спам"; on: m.autoMode; onToggled: v => m.autoMode = v }
                Txt { text: "Слова для перевірки (через кому)"; font.weight: 600 }
                Area { id: words; width: parent.width; least: 64; most: 95; hint: "Слова та фрази" }
                Txt { text: "Дозволені домени (через кому)"; font.weight: 600 }
                Area { id: domains; width: parent.width; least: 64; most: 95; hint: "youtube.com, open.spotify.com" }
                Btn { objectName:"modSave"; text: "Зберегти налаштування"; icon: "save"; kind: "acc"; enabled: !m.busy; onClicked: m.ask("settings", m.autoMode ? "Зберегти фільтри та дозволити автовидалення повторюваного спаму?" : "Зберегти фільтри в режимі ручного розгляду?", {auto:m.autoMode, words:words.text, domains:domains.text}) }
            }
            Panel { title: "Робота 24/7"
                Txt { width: parent.width; text: "Модератор працює у фоні, поки MusicLF запущено (також у треї). Сон або вимкнення ПК перериває спостереження. Для автономної роботи потрібен окремий постійно увімкнений сервер; не запускай один токен одночасно на двох пристроях."; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
            }
        }
    }
    Rectangle { anchors.fill: parent; z: 12; visible: !!m.confirm; color: Theme.a(Theme.bg,.85)
        MouseArea { anchors.fill: parent }
        Card { width: Math.min(parent.width-54,520); height: question.height+32; anchors.centerIn: parent; radius: Theme.r(15)
            Column { id: question; x: 16; y: 16; width: parent.width-32; spacing: 14
                Txt { text: "Підтвердження дії"; font.pixelSize: 20; font.weight: 600 }
                Txt { width: parent.width; text: m.confirm ? m.confirm.label : ""; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Row { spacing: 8
                    Btn { objectName:"modConfirm"; text: "Підтвердити"; kind: "acc"; enabled: !m.busy; onClicked: { const c=m.confirm; m.confirm=null; if(c) m.request(c.op,c.fields) } }
                    Btn { objectName:"modCancel"; text: "Скасувати"; onClicked: m.confirm = null }
                }
            }
        }
    }
}
