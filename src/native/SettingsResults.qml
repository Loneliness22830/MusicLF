import QtQuick

Card {
    id: results
    required property var host
    readonly property var rows: host.hits
    radius: Theme.r(16)
    onRowsChanged: {
        list.currentIndex = rows.length ? 0 : -1
        list.positionViewAtBeginning()
    }
    function step(delta) {
        if (rows.length) list.currentIndex = Math.max(0, Math.min(rows.length - 1, list.currentIndex + delta))
    }
    function follow() {
        if (list.currentIndex >= 0 && list.currentIndex < rows.length) host.jump(rows[list.currentIndex])
    }
    Txt {
        x: 22; y: 12
        height: 36
        width: parent.width - 84
        font.family: Theme.head
        font.weight: Theme.hw
        font.capitalization: Theme.hcaps
        font.pixelSize: Theme.px(28, 19)
        text: (results.host.changedOnly ? "Змінені параметри" : "Результати пошуку") + "  ·  " + results.rows.length
    }
    Btn {
        anchors { right: parent.right; rightMargin: 14; top: parent.top; topMargin: 14 }
        icon: "close"; kind: "ghost"; tip: "Повернутися до налаштувань"
        onClicked: results.host.cancelSearch()
    }
    Txt {
        x: 22; y: 51
        width: parent.width - 44
        text: results.host.changedOnly ? "Параметри, які відрізняються від стандартних." : "↑ ↓  Вибрати     Enter  Відкрити     Esc  Закрити"
        color: Theme.muted
        font.pixelSize: 13
    }
    Column {
        anchors.centerIn: parent
        visible: !results.rows.length
        spacing: 10
        Icon { anchors.horizontalCenter: parent.horizontalCenter; name: results.host.changedOnly ? "check" : "search"; size: 28; color: Theme.link }
        Txt { anchors.horizontalCenter: parent.horizontalCenter; font.weight: 600; text: results.host.changedOnly ? "Усі параметри в цьому списку стандартні" : "Нічого не знайдено" }
        Txt { anchors.horizontalCenter: parent.horizontalCenter; color: Theme.muted; font.pixelSize: 13; visible: !results.host.changedOnly; text: "Спробуй коротший запит, наприклад «канал» або «звук»." }
    }
    ListView {
        id: list
        anchors { fill: parent; topMargin: 81; leftMargin: 10; rightMargin: 14; bottomMargin: 10 }
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: results.rows
        spacing: 2
        delegate: SettingsLink {
            id: hit
            required property var modelData
            required property int index
            readonly property bool hiddenField: !!modelData.field && !results.host.shown(modelData.field)
            label: modelData.title
            width: list.width
            height: Math.max(62, texts.height + 18)
            selected: ListView.isCurrentItem
            onFollow: results.host.jump(modelData)
            onActiveFocusChanged: if (activeFocus) list.currentIndex = index
            Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: hit.modelData.icon; color: hit.selected ? hit.ink : Theme.link }
            Column {
                id: texts
                x: 46
                width: parent.width - 82
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3
                Txt { width: parent.width; text: hit.label; font.weight: 600; color: hit.ink; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt {
                    width: parent.width
                    font.pixelSize: 12
                    color: hit.muted
                    text: hit.modelData.path + (hit.hiddenField ? "   ·   Приховано" : "")
                }
            }
            Icon { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } size: 15; name: "right"; color: hit.muted }
        }
    }
    Bar { view: list }
}
