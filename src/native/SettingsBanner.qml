import QtQuick

// Стан публікацій завжди походить із тієї самої відповіді, що й перемикач паузи.
Rectangle {
    id: banner
    required property var host
    readonly property var bot: host.live.bot
    readonly property bool paused: !!host.vals.paused
    readonly property int today: host.live.today
    readonly property color ink: Theme.nightAccent
    height: 158
    radius: Theme.r(16)
    color: Theme.night
    border.color: Theme.nightEdge
    clip: true

    // Платівка й звукова хвиля. Геометрія масштабується без растрових ресурсів.
    Item {
        id: sleeve
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        width: Math.min(390, parent.width * .38)
        height: parent.height
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Repeater {
                model: Math.floor(sleeve.width / 6)
                Item {
                    required property int index
                    width: 3
                    height: sleeve.height
                    Rectangle {
                        anchors.centerIn: parent
                        width: 3
                        height: 4 + 54 * Math.pow(Math.sin(index * .14), 2) * (.28 + .72 * Math.abs(Math.cos(index * 1.73)))
                        color: banner.ink
                        opacity: .22 + .6 * Math.min(1, index / 12)
                        radius: 1.5
                    }
                }
            }
        }
        Rectangle {
            anchors { right: parent.right; rightMargin: Theme.r(10); verticalCenter: parent.verticalCenter; verticalCenterOffset: 16 }
            width: Math.min(242, sleeve.width * .74)
            height: width
            radius: width / 2
            color: Theme.night
            border.color: banner.ink
            Repeater {
                model: 19
                Rectangle {
                    required property int index
                    anchors.centerIn: parent
                    width: parent.width * (.97 - index * .031)
                    height: width
                    radius: width / 2
                    color: "transparent"
                    border.color: Theme.a(banner.ink, index % 5 ? .24 : .64)
                }
            }
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * .38
                height: width
                radius: width / 2
                color: banner.ink
                Rectangle { anchors.centerIn: parent; width: 12; height: 12; radius: 6; color: Theme.night }
                Txt {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height * .16
                    font.family: Theme.tagFont
                    font.weight: Theme.tagW
                    font.pixelSize: 11
                    color: Theme.ink(banner.ink)
                    text: "L.F."
                }
            }
        }
    }

    Column {
        x: 24
        y: 17
        width: banner.width - sleeve.width - 32
        spacing: 3
        Row {
            spacing: 7
            Icon { name: "send"; color: banner.ink; size: 14; anchors.verticalCenter: parent.verticalCenter }
            Txt { text: "TELEGRAM"; color: banner.ink; font.family: Theme.tagFont; font.weight: Theme.tagW; font.pixelSize: 12; font.letterSpacing: 1.4 }
        }
        Txt {
            width: parent.width
            height: 39
            text: banner.bot.ok ? banner.bot.channel : "Підключи свій канал"
            font.family: Theme.head
            font.weight: Theme.hw
            font.pixelSize: Theme.px(34, 24)
            color: Theme.paper
        }
        Txt {
            width: parent.width
            text: !banner.bot.ok ? "Для публікацій додай бота й адресу каналу."
                  : (banner.paused ? "Автопублікація на паузі" : "Автопублікацію ввімкнено")
                    + "  ·  " + banner.today + " " + App.plural(banner.today, "пост", "пости", "постів") + " сьогодні"
            color: Theme.paper2
            font.pixelSize: 13
            elide: Text.ElideRight
        }
        Item { width: 1; height: 5 }
        Row {
            spacing: 10
            Btn {
                kind: "acc"
                text: banner.bot.ok ? "Канал і бот" : "Підключити"
                icon: banner.bot.ok ? "settings" : "link"
                onClicked: banner.bot.ok ? banner.host.open("channel") : App.askSetup("")
            }
            Btn { icon: "calendar"; text: "Розклад"; onClicked: banner.host.open("plan") }
        }
    }
}
