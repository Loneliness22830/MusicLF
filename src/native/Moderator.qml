import QtQuick

Item {
    id: m
    objectName: "moderatorPage"
    property var st: ({items: [], pending: 0})
    property bool busy: false
    property bool loaded: false
    property string view: "journal"
    property string filt: "all"
    property string selected: ""
    property var confirm: null
    property bool autoMode: false
    property bool warningMode: true
    property var userInfo: null
    function selectUser(uid) {
        if (busy || !uid) return
        m.view="users"; userQuery.text=String(uid); m.userInfo=null
        m.request("user_info",{uid:String(uid)})
    }
    function userAction(op,label) {
        if (!userInfo || busy) return
        const target = userInfo
        const fields={uid:target.uid}
        if (op === "user_mute") {
            const mins=Number(userMinutes.text)
            if (!Number.isInteger(mins) || mins<1 || mins>1440) { App.toast("Мут: від 1 до 1440 хв","error"); return }
            fields.minutes=mins; label+=" на "+mins+" хв (попередження скинуться)"
        }
        m.ask(op,label+"?\n"+target.name+" · ID "+target.uid,fields)
    }
    readonly property var review: ["pending","warning_failed","mute_failed","warning_sending","mute_sending"]
    property var journalItems: []
    property string journalVersion: ""
    readonly property var event: journalItems.find(x => x.id === selected) || null
    readonly property var rows: journalItems.filter(x => filt === "all" || review.includes(x.status))
    function take(r, op) {
        busy = false
        if (!r.ok) return
        const signature=JSON.stringify(r.items || [])
        if(signature!==journalVersion){journalVersion=signature;journalItems=r.items || []}
        st = r
        if (op === "user_info") { userInfo=r.user_info || null; userMinutes.text=String(r.mute_minutes || 15) }
        if (!loaded || op === "connect" || op === "settings") {
            group.text = r.chat_id || ""; words.text = r.words; domains.text = r.domains; autoMode = r.auto; warningMode = r.auto_warn; muteField.text = String(r.mute_minutes || 15)
        }
        if (!loaded && !r.configured) view = "settings"
        loaded = true
        if (op === "connect") token.text = ""
        if (!event || !rows.some(x => x.id === selected)) selected = rows.length ? rows[0].id : ""
        if (op && (op.startsWith("user_") && op !== "user_info" || op === "clear_strike") && m.view === "users" && userInfo) {
            const uid=userInfo.uid; userInfo=null; m.request("user_info",{uid:uid})
        }
        if (op && op !== "state" && op !== "user_info") App.toast(op === "diagnose" ? "Перевірку виконано" : op === "test" ? "Тест надіслано до чату" : "Налаштування / дія збережені", "")
    }
    function request(op, values) {
        if (busy) return
        busy = true
        App.call("md", Object.assign({op: op}, values || {}), r => take(r, op), m)
    }
    function ask(op, label, values) {
        if (busy) return
        confirm = {op: op, label: label, fields: Object.assign({}, values || {}, {confirmed: true})}
    }
    function sanction(op, label) {
        if (event) ask(op, label + "\nУчасник: " + event.user + " · " + event.reasons.join("; "), {id: event.id})
    }
    function status(k) {
        return ({pending:"На розгляді", auto_deleted:"Автовидалено", deleted:"Видалено", warned:"Попереджено", muted:"Мут", unmuted:"Мут знято", auto_warned:"Автопопередження", auto_muted:"Автомут", warning_failed:"Помилка попередження", mute_failed:"Помилка муту", warning_sending:"Попередження — перевірити", mute_sending:"Мут — перевірити", rules_sent:"Правила надіслано", ping_sent:"Перевірка /ping", test_sent:"Тест надіслано", paired:"Приватний доступ", private_view:"Приватне меню", private_denied:"Доступ відхилено", pair_created:"Код створено", revoked:"Доступ відкликано", strike_reset:"Попередження скинуто", settings_saved:"Налаштовано", service_started:"Запущено", service_stopped:"Зупинено", action_failed:"Дія не виконана", banned:"Заблоковано", dismissed:"Пропущено", unbanned:"Розблоковано"})[k] || k
    }
    Component.onCompleted: request("state")
    Component.onDestruction: App.cancelCalls(m)
    Connections { target: App; function onVisualActiveChanged(){if(App.visualActive && m.loaded && !m.busy && !m.confirm)m.request("state")} }
    Timer { interval: App.visualActive ? 5000 : 30000; repeat: true; running: App.foreground && m.loaded; onTriggered: if (!m.busy && !m.confirm) m.request("state") }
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
        items: [{k:"journal", t:"Журнал (" + (m.st.pending || 0) + ")", icon:"list"},{k:"warnings",t:"Попередження (" + ((m.st.strikes || []).length) + ")",icon:"alert"},{k:"users",t:"Учасники",icon:"user"},{k:"settings",t:"Налаштування",icon:"settings"}]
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
                id: events; y: 43; width: parent.width; height: parent.height - y; clip: true; spacing: 5; model: journal.visible ? m.rows : []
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
                Txt { width: parent.width; text: m.event ? m.event.user + (m.event.uid ? " · ID "+m.event.uid : "") + " · " + m.status(m.event.status) + (m.event.mute_minutes ? " · " + m.event.mute_minutes + " хв" : "") : ""; font.pixelSize: 21; font.weight: 600; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt { width: parent.width; text: m.event ? m.event.reasons.join("\n") : ""; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Rectangle { width: parent.width; height: excerpt.height + 22; radius: Theme.r(10); color: Theme.field; border.color: Theme.line
                    TextEdit { id: excerpt; x: 11; y: 11; width: parent.width-22; text: m.event ? m.event.text : ""; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; readOnly: true; selectByMouse: true; font.pixelSize: 14; color: Theme.text }
                }
                Txt { width: parent.width; visible: !!m.event && !!m.event.warning_count; text: m.event ? "Попередження: " + m.event.warning_count + "/3" : ""; color: Theme.link }
                Repeater { model: m.event && m.event.actions ? m.event.actions : []
                    Txt { required property var modelData; width: detailCol.width; wrapMode: Text.Wrap; elide: Text.ElideNone
                        text: modelData.at.replace("T"," ") + " · " + (modelData.ok ? "✓ " : "⚠ ") + modelData.action + (modelData.detail ? " — " + modelData.detail : "")
                        color: modelData.ok ? Theme.muted : Theme.badInk; font.pixelSize: 13
                    }
                }
                Flow { width: parent.width; spacing: 7; visible: !!m.event && m.review.includes(m.event.status)
                    Btn { objectName:"modDismiss"; text: "Пропустити"; icon: "check"; enabled: !m.busy; onClicked: m.sanction("dismiss","Позначити запис як дозволений?") }
                    Btn { objectName:"modWarn"; text: "Попередити"; icon: "alert"; enabled: !m.busy; onClicked: m.sanction("warn","Надіслати ручне попередження? Третє призводить до муту.") }
                    Btn { objectName:"modDelete"; text: "Видалити"; icon: "trash"; kind: "red"; enabled: !m.busy; onClicked: m.sanction("delete","Видалити це повідомлення з коментарів?") }
                    Btn { text: "Мут " + (m.st.mute_minutes || 15) + " хв"; icon: "mute"; kind: "red"; enabled: !m.busy && !!m.st.can_restrict; onClicked: m.sanction("mute","Обмежити можливість писати на " + (m.st.mute_minutes || 15) + " хв?") }
                    Btn { text: "Блокувати"; icon: "lock"; kind: "redfill"; enabled: !m.busy && !!m.st.can_restrict; onClicked: m.sanction("ban","Заблокувати цього учасника? Telegram також може видалити його попередні повідомлення.") }
                }
                Btn { text:"Керувати учасником"; visible: !!m.event && !!m.event.uid; icon:"user"; enabled: !m.busy; onClicked: m.selectUser(m.event.uid) }
            }
            Column { visible: !m.event; anchors.centerIn: parent; spacing: 6
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "shield"; size: 48; color: Theme.muted }
                Txt { text: "Обери запис журналу"; color: Theme.muted }
            }
        }
    }
    Card {
        id: strikeCard; x: 34; y: 154; width: parent.width - 68; height: parent.height-y-24; radius: Theme.r(16); visible: m.view === "warnings"
        ListView { id: strikeList; x: 14; y: 14; width: parent.width-28; height: parent.height-28; clip: true; spacing: 7; model: strikeCard.visible ? m.st.strikes || [] : []
            delegate: Rectangle { id: strikeRow; required property var modelData; width: strikeList.width; height: 72; radius: Theme.r(10); color: Theme.field; border.color: Theme.line
                Txt { x: 12; y: 10; width: parent.width-140; text: strikeRow.modelData.name + " · ID "+strikeRow.modelData.uid+" · " + strikeRow.modelData.count + "/3"; font.weight: 600 }
                Txt { x: 12; y: 39; width: parent.width-140; text: "Останнє: " + strikeRow.modelData.last.replace("T"," "); color: Theme.muted; font.pixelSize: 12 }
                Btn { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: "Керувати"; icon: "user"; enabled: !m.busy; onClicked: m.selectUser(strikeRow.modelData.uid) }
            }
        }
        Txt { anchors.centerIn: parent; visible: !(m.st.strikes || []).length; color: Theme.muted; text: "Активних попереджень немає" }
    }
    Flickable {
        id: users; x: 34; y: 154; width: parent.width - 68; height: parent.height-y-24
        visible: m.view === "users"; clip: true; contentHeight: usersCol.height
        Column {
            id: usersCol; width: parent.width; spacing: 12
            Panel {
                title: "Керування учасником"
                Txt { width: parent.width; text: "Введи Telegram ID або @нік, відомий із журналу. Перед кожною санкцією перевіряються права в Telegram."; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.muted }
                Row {
                    width: parent.width; spacing: 8
                    Field { id:userQuery; objectName:"modUserQuery"; width: parent.width-checkUser.width-8; height:38; hint:"Telegram ID або @нік"; icon:"user"; onTextChanged: if(m.userInfo && text !== m.userInfo.uid && text !== m.userInfo.name) m.userInfo=null }
                    Btn { id:checkUser; objectName:"modFindUser"; text:"Перевірити"; icon:"search"; enabled:!m.busy && !!userQuery.text.trim() && !!m.st.configured; onClicked:{m.userInfo=null; m.request("user_info",{uid:userQuery.text.trim()})} }
                }
                Column {
                    width: parent.width; spacing: 8; visible:!!m.userInfo
                    Txt { width:parent.width; text:m.userInfo ? m.userInfo.name+" · ID "+m.userInfo.uid : ""; font.pixelSize:20; font.weight:600 }
                    Txt { width:parent.width; text:m.userInfo ? "Статус Telegram: "+({creator:"Власник",administrator:"Адміністратор",member:"Учасник",restricted:"Обмежено",left:"Вийшов",kicked:"Заблоковано"})[m.userInfo.status]+" · Попередження "+m.userInfo.count+"/3" : ""; color:Theme.muted; wrapMode:Text.Wrap;elide:Text.ElideNone }
                    Txt { width:parent.width; visible:!!m.userInfo && !!m.userInfo.restricted; color:Theme.link; text:m.userInfo && m.userInfo.until ? "Обмеження до "+new Date(m.userInfo.until*1000).toLocaleString(Qt.locale(),"dd.MM.yyyy HH:mm") : "Індивідуальні обмеження без визначеного терміну" }
                    Flow {
                        width:parent.width; spacing:7
                        enabled: !!m.userInfo && !m.userInfo.admin && !m.userInfo.bot && !m.busy
                        Btn { objectName:"modUserWarn"; text:"Попередити"; icon:"alert"; enabled:!!m.userInfo && ["member","restricted"].includes(m.userInfo.status); onClicked:m.userAction("user_warn","Надіслати попередження (третє призводить до муту)") }
                        Btn { objectName:"modUserUnwarn"; text:"−1 попередження"; enabled:!!m.userInfo && m.userInfo.count>0; onClicked:m.userAction("user_unwarn","Зняти одне попередження") }
                        Btn { objectName:"modUserClear"; text:"Скинути всі"; icon:"undo"; enabled:!!m.userInfo && m.userInfo.count>0; onClicked:m.userAction("clear_strike","Скинути всі попередження") }
                    }
                    Flow {
                        width:parent.width; spacing:7
                        enabled: !!m.userInfo && !m.userInfo.admin && !m.userInfo.bot && !!m.st.can_restrict && !m.busy
                        Field { id:userMinutes; width:105; height:36; hint:"Хвилини"; icon:"clock" }
                        Btn { objectName:"modUserMute"; text:"Мут (хв)"; kind:"red"; enabled:!!m.userInfo && ["member","restricted"].includes(m.userInfo.status); onClicked:m.userAction("user_mute","Замутити") }
                        Btn { objectName:"modUserUnmute"; text:"Зняти мут"; icon:"undo"; enabled:!!m.userInfo && m.userInfo.restricted; onClicked:m.userAction("user_unmute","Зняти індивідуальні обмеження, залишивши правила чату") }
                        Btn { objectName:"modUserBan"; text:"Бан"; kind:"redfill"; enabled:!!m.userInfo && !m.userInfo.banned; onClicked:m.userAction("user_ban","Заблокувати (Telegram може видалити попередні повідомлення)") }
                        Btn { objectName:"modUserUnban"; text:"Зняти бан"; icon:"undo"; enabled:!!m.userInfo && m.userInfo.banned; onClicked:m.userAction("user_unban","Зняти бан (користувач зможе приєднатися знову)") }
                    }
                }
            }
            Panel {
                title:"Мути й бани в журналі"; note:"Перевіряй поточний статус перед дією"
                Txt { visible:!(m.st.sanctions || []).length; text:"Активних записів немає"; color:Theme.muted }
                Repeater {
                    model:users.visible ? m.st.sanctions || [] : []
                    Row {
                        required property var modelData
                        width:parent.width; height:40; spacing:8
                        Txt { width:parent.width-goUser.width-8; height:parent.height; text:modelData.name+" · ID "+modelData.uid+" · "+(modelData.kind==="ban"?"Бан":(modelData.until?"Мут до "+new Date(modelData.until*1000).toLocaleString(Qt.locale(),"dd.MM HH:mm"):"Мут без терміну")) }
                        Btn { id:goUser; text:"Перевірити"; icon:"user"; enabled:!m.busy; onClicked:m.selectUser(modelData.uid) }
                    }
                }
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
                Txt { width: parent.width; color: Theme.muted; text: "За слова зі списку лайки бот надсилає попередження без посилання. Три попередження — мут, після успішного муту лічильник скидається. Правила надсилаються лише за прямим запитом: rules, /rules, правила чату. Підозрілі посилання залишаються на ручний розгляд, якщо не ввімкнено автовидалення спаму."; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
                Sw { objectName:"modWarnAuto"; text: "Автопопередження за лайку та мут після 3"; on: m.warningMode; onToggled: v => m.warningMode = v }
                Txt { text: "Тривалість муту (хвилин, 1–1440)"; font.weight: 600 }
                Field { id: muteField; objectName:"modMuteMinutes"; width: parent.width; height: 36; icon: "clock"; hint: "15" }
                Txt { visible: !!m.st.configured && !m.st.can_restrict; width: parent.width; color: Theme.badInk; text: "Для автоматичного муту дай боту право обмежувати учасників."; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Sw { objectName:"modAuto"; text: "Видаляти очевидний повторюваний спам"; on: m.autoMode; onToggled: v => m.autoMode = v }
                Txt { text: "Слова для перевірки (через кому)"; font.weight: 600 }
                Area { id: words; width: parent.width; least: 64; most: 95; hint: "Слова та фрази" }
                Txt { text: "Дозволені домени (через кому)"; font.weight: 600 }
                Area { id: domains; width: parent.width; least: 64; most: 95; hint: "youtube.com, open.spotify.com" }
                Btn { objectName:"modSave"; text: "Зберегти налаштування"; icon: "save"; kind: "acc"; enabled: !m.busy; onClicked: m.ask("settings", "Зберегти фільтри? Автопопередження: " + (m.warningMode ? "так, мут "+muteField.text+" хв після трьох" : "ні") + ". Автовидалення спаму: " + (m.autoMode ? "так" : "ні"), {auto:m.autoMode, auto_warn:m.warningMode, mute_minutes:muteField.text, words:words.text, domains:domains.text}) }
            }
            Panel { title: "Приватний доступ"; note: "Адміністраторів: " + (m.st.private_count || 0)
                Txt { width: parent.width; text: "Створи одноразовий код, відкрий особистий чат бота і надішли команду. Код діє 5 хвилин, а бот перевіряє твої права адміністратора групи. У приватному меню доступні /help, /user ID, /warnings, /muted, /bans, /warn, /unwarn, /clearwarnings, /mute, /unmute, /ban, /unban. Санкції потребують окремого підтвердження протягом 2 хвилин та права обмежувати учасників."; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
                Flow { width: parent.width; spacing: 7
                    Btn { objectName:"modPair"; text: "Створити код доступу"; icon: "lock"; kind: "acc"; enabled: !!m.st.configured && !!m.st.enabled && !m.busy; onClicked: m.ask("pair","Створити одноразовий код доступу для адміністратора?") }
                    Btn { text: "Відкрити бота"; icon: "out"; enabled: !!m.st.username; onClicked: backend.web("https://t.me/" + m.st.username) }
                    Btn { text: "Відкликати доступи"; icon: "trash"; kind: "red"; enabled: !!m.st.private_count && !m.busy; onClicked: m.ask("revoke","Відкликати всі приватні доступи?") }
                }
                Txt { visible: !!m.st.pair_code; width: parent.width; wrapMode: Text.WrapAnywhere; elide: Text.ElideNone; text: m.st.pair_code ? "/start " + m.st.pair_code : ""; color: Theme.link }
                Btn { visible: !!m.st.pair_code; text: "Скопіювати команду (" + (m.st.pair_left || 0) + " с)"; icon: "copy"; onClicked: backend.copy("/start " + m.st.pair_code) }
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
