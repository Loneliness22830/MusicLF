import QtQuick

Item {
    id: n
    objectName: "notesPage"
    property var items: []
    property string sel: ""
    property string find: ""
    property bool busy: true
    property bool editing: false
    property bool pinned: false
    property bool askDelete: false
    readonly property var current: items.find(x => x.id === sel) || null
    readonly property var shown: items.filter(x => {
        const q = find.trim().toLowerCase()
        return !q || (x.title + "\n" + x.body + "\n" + x.url).toLowerCase().includes(q)
    })
    function take(r) {
        busy = false
        if (!r.ok) return
        items = r.items
        if (r.selected && items.some(x => x.id === r.selected)) sel = r.selected
        else if (!current) sel = items.length ? items[0].id : ""
    }
    function act(op, fields, done) {
        if (busy) return
        busy = true
        App.call("nt", Object.assign({op: op}, fields || {}), r => {
            take(r)
            if (r.ok && done) done()
        })
    }
    function edit(item) {
        if (busy) return
        askDelete = false
        editing = true
        editor.noteId = item ? item.id : ""
        titleField.text = item ? item.title : ""
        bodyField.text = item ? item.body : ""
        urlField.text = item ? item.url : ""
        pinned = item ? item.pinned : false
        titleField.input.forceActiveFocus()
    }
    function save() {
        if (!editing || busy || !titleField.text.trim()) return
        act("save", {id: editor.noteId, title: titleField.text, body: bodyField.text,
                     url: urlField.text, pinned: pinned}, () => { editing = false; find = ""; search.text = "" })
    }
    Component.onCompleted: App.call("nt", {op: "state"}, take)

    Head {
        x: 34; y: 26; width: parent.width - 68
        title: "Нотатки"
        sub: "Важливі посилання та власні записи · зберігаються на цьому ПК"
        Btn { objectName: "notesAdd"; text: "Додати"; icon: "plus"; kind: "acc"; implicitHeight: 38; enabled: !n.busy && !n.editing; onClicked: n.edit(null) }
    }

    Card {
        id: card
        x: 34; y: 108; width: parent.width - 68; height: parent.height - y - 26
        radius: Theme.r(16)
        Item {
            id: side
            x: 14; y: 14; width: Math.max(205, Math.min(card.width * .36, 315)); height: card.height - 28
            Field { id: search; objectName: "notesSearch"; width: parent.width; height: 38; icon: "search"; hint: "Знайти нотатку"; onEdited: t => n.find = t; text: n.find }
            Txt { y: 49; color: Theme.muted; font.pixelSize: 12; text: "ЗАПИСИ  ·  " + n.shown.length }
            ListView {
                id: list; objectName: "notesList"
                y: 77; width: parent.width; height: parent.height - y
                clip: true; spacing: 5; model: n.shown; boundsBehavior: Flickable.StopAtBounds
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    width: list.width; height: 65; radius: Theme.r(10)
                    color: n.sel === modelData.id ? Theme.mix(Theme.card, Theme.accent, Theme.selK) : hover.hovered ? Theme.fill : "transparent"
                    Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 130 } }
                    Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: row.modelData.pinned ? "pin" : "notes"; size: 19; color: row.modelData.pinned ? Theme.link : Theme.muted }
                    Txt { x: 38; y: 9; width: parent.width - 48; height: 24; font.weight: 600; text: row.modelData.title }
                    Txt { x: 38; y: 35; width: parent.width - 48; height: 20; color: Theme.muted; font.pixelSize: 12; text: row.modelData.url || row.modelData.body.replace(/\n/g, " ") || "Порожня нотатка" }
                    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { n.sel = row.modelData.id; n.askDelete = false } }
                }
            }
            Txt { visible: !n.shown.length && !n.busy; anchors.centerIn: list; text: n.find ? "Нічого не знайдено" : "Немає нотаток"; color: Theme.muted }
        }
        Rectangle { x: side.x + side.width + 12; y: 14; width: 1; height: card.height - 28; color: Theme.line }
        Item {
            id: detail
            x: side.x + side.width + 26; y: 14; width: card.width - x - 14; height: card.height - 28
            Column {
                visible: !!n.current; width: parent.width; spacing: 10
                Txt { width: parent.width; text: n.current ? n.current.title : ""; font.pixelSize: 23; font.weight: 700; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt { width: parent.width; text: n.current && n.current.updated ? "Змінено " + n.current.updated.replace("T", " ") : "Важливе посилання"; font.pixelSize: 12; color: Theme.muted }
                Flow {
                    width: parent.width; spacing: 6
                    Btn { objectName: "notesEdit"; text: "Редагувати"; icon: "pen"; enabled: !n.busy; onClicked: n.edit(n.current) }
                    Btn { objectName: "notesPin"; text: n.current && n.current.pinned ? "Відкріпити" : "Закріпити"; icon: "pin"; enabled: !n.busy; onClicked: n.act("pin", {id: n.sel}) }
                    Btn { objectName: "notesDelete"; text: "Видалити"; icon: "trash"; kind: "red"; enabled: !n.busy; onClicked: n.askDelete = true }
                }
                Rectangle {
                    visible: n.askDelete; width: parent.width; height: visible ? confirmCol.height + 20 : 0; radius: Theme.r(10); color: Theme.fill; border.color: Theme.danger
                    Column { id: confirmCol; x: 10; y: 10; width: parent.width - 20; spacing: 7
                        Txt { width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; text: "Видалити цю нотатку? Дія незворотна."; color: Theme.badInk }
                        Row { spacing: 7
                            Btn { objectName: "notesConfirmDelete"; text: "Видалити"; kind: "redfill"; enabled: !n.busy; onClicked: n.act("delete", {id: n.sel, confirmed: true}, () => n.askDelete = false) }
                            Btn { text: "Скасувати"; onClicked: n.askDelete = false }
                        }
                    }
                }
                Rectangle {
                    id: linkBox
                    visible: !!n.current && !!n.current.url; width: parent.width; height: visible ? links.height + 22 : 0; radius: Theme.r(10); color: Theme.field; border.color: Theme.line
                    Column { id: links; x: 11; y: 11; width: parent.width - 22; spacing: 8
                        Txt { width: parent.width; wrapMode: Text.WrapAnywhere; elide: Text.ElideNone; text: n.current ? n.current.url : ""; color: Theme.link; font.pixelSize: 13 }
                        Flow { width: parent.width; spacing: 7
                            Btn { objectName: "notesOpen"; text: "Відкрити"; icon: "out"; kind: "acc"; onClicked: if (n.current && /^https:\/\//i.test(n.current.url)) backend.web(n.current.url) }
                            Btn { text: "Копіювати"; icon: "copy"; onClicked: { backend.copy(n.current.url); App.toast("Посилання скопійовано", "") } }
                        }
                    }
                }
                Flickable {
                    width: parent.width; height: Math.max(45, detail.height - y - 8); contentHeight: noteText.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                    TextEdit { id: noteText; width: parent.width; text: n.current ? n.current.body : ""; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; font.family: Theme.font; font.pixelSize: 14; color: Theme.text; selectionColor: Theme.accent; selectedTextColor: Theme.on }
                }
            }
            Column {
                anchors.centerIn: parent; spacing: 9; visible: !n.current
                Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "notes"; size: 42; color: Theme.muted }
                Txt { text: n.busy ? "Завантаження…" : "Додай першу нотатку"; color: Theme.muted }
            }
        }
    }
    // Власний редактор без QtQuick.Controls: сумісний із поточним легким інсталятором.
    Rectangle {
        id: editor
        objectName: "notesEditor"
        property string noteId: ""
        anchors.fill: parent; z: 12; visible: n.editing; color: Theme.a(Theme.bg, .85)
        MouseArea { anchors.fill: parent }
        Card { id: dialog; width: Math.min(parent.width - 60, 580); height: editCol.height + 32; anchors.centerIn: parent; radius: Theme.r(16)
            Column { id: editCol; x: 16; y: 16; width: parent.width - 32; spacing: 10
                Txt { text: editor.noteId ? "Редагування нотатки" : "Нова нотатка"; font.pixelSize: 22; font.weight: 700 }
                Field { id: titleField; objectName: "notesTitle"; width: parent.width; height: 38; hint: "Назва (обов'язково)"; onAccepted: bodyField.input.forceActiveFocus() }
                Area { id: bodyField; objectName: "notesBody"; width: parent.width; least: 125; most: 160; hint: "Текст нотатки"; onSave: n.save() }
                Field { id: urlField; objectName: "notesUrl"; width: parent.width; height: 36; icon: "link"; hint: "Посилання https:// (необов'язково)" }
                Btn { objectName: "notesEditorPin"; icon: "pin"; text: n.pinned ? "Закріплено" : "Закріпити"; kind: n.pinned ? "acc" : "solid"; onClicked: n.pinned = !n.pinned }
                Txt { width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.muted; font.pixelSize: 12; text: "Зберігай постійні посилання. Одноразові коди входу та ключі доступу тут не потрібні." }
                Row { spacing: 8
                    Btn { objectName: "notesSave"; text: "Зберегти"; icon: "save"; kind: "acc"; enabled: !n.busy && !!titleField.text.trim(); onClicked: n.save() }
                    Btn { objectName: "notesCancel"; text: "Скасувати"; enabled: !n.busy; onClicked: n.editing = false }
                }
            }
        }
    }
}
