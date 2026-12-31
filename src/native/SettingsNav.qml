import QtQuick

Card {
    id: menu
    required property var host
    readonly property bool tight: height < 542
    readonly property int rowHeight: tight ? 48 : 61
    radius: Theme.r(16)

    Flickable {
        id: view
        anchors { fill: parent; margins: 8 }
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        contentHeight: items.height
        function reveal(row) {
            if (row.y < contentY) contentY = row.y
            else if (row.y + row.height > contentY + height) contentY = row.y + row.height - height
        }
        Column {
            id: items
            width: parent.width
            spacing: menu.tight ? 2 : 4
            SettingsLink {
                id: overview
                width: parent.width
                height: 42
                label: "Огляд"
                selected: !menu.host.listing && menu.host.cur.id === "home"
                onFollow: menu.host.open("home")
                onActiveFocusChanged: if (activeFocus) view.reveal(this)
                Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: "grid"; color: overview.ink }
                Txt { x: 46; height: parent.height; text: overview.label; color: overview.ink; font.weight: 600 }
            }
            SettingsLink {
                id: diff
                width: parent.width
                height: 42
                label: "Змінені"
                selected: menu.host.changedOnly
                onFollow: menu.host.showChanges()
                onActiveFocusChanged: if (activeFocus) view.reveal(this)
                Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: "pen"; color: diff.ink }
                Txt { x: 46; height: parent.height; text: diff.label; color: diff.ink; font.weight: 600 }
                Rectangle {
                    anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    width: Math.max(25, count.implicitWidth + 12)
                    height: 22
                    radius: Theme.r(7)
                    color: Theme.a(diff.ink, .10)
                    Txt { id: count; anchors.centerIn: parent; color: diff.ink; font.pixelSize: 12; font.weight: 600; text: menu.host.changed.length }
                }
            }
            Item {
                width: parent.width
                height: menu.tight ? 29 : 38
                Rectangle { x: 12; y: 6; width: parent.width - 24; height: 1; color: Theme.line }
                Txt {
                    x: 14
                    y: menu.tight ? 11 : 17
                    text: "РОЗДІЛИ"
                    color: Theme.muted
                    font.family: Theme.tagFont
                    font.weight: Theme.tagW
                    font.pixelSize: 11
                    font.letterSpacing: 1.4
                }
            }
            Repeater {
                model: menu.host.layout.nav.filter(g => g.id !== "home")
                SettingsLink {
                    id: row
                    required property var modelData
                    readonly property bool dot: menu.host.changed.some(h => menu.host.layout.pages[h.page].group.id === modelData.id)
                    label: modelData.title
                    width: items.width
                    height: menu.rowHeight
                    selected: !menu.host.listing && menu.host.cur.group.id === modelData.id
                    onFollow: menu.host.open(modelData.tabs[0].id)
                    onActiveFocusChanged: if (activeFocus) view.reveal(this)
                    Icon { x: 13; size: 20; name: row.modelData.icon; anchors.verticalCenter: parent.verticalCenter; color: row.selected ? row.ink : Theme.ico }
                    Column {
                        x: 46
                        width: parent.width - 52
                        spacing: 3
                        anchors.verticalCenter: parent.verticalCenter
                        Txt { width: parent.width - 14; text: row.label; color: row.ink; font.weight: 600; font.pixelSize: 15 }
                        Txt { width: parent.width; text: row.modelData.sub; color: row.muted; font.pixelSize: 12 }
                    }
                    Rectangle {
                        visible: row.dot
                        anchors { right: parent.right; rightMargin: 12 }
                        y: parent.height / 2 - 12
                        width: 6; height: 6; radius: 3
                        color: row.selected ? row.ink : Theme.link
                    }
                }
            }
        }
    }
    Bar { view: view }
}
