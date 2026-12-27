import QtQuick

// Вкладки, яких у новій програмі ще немає
Item {
    Head { x: 34; y: 30; width: parent.width - 68; title: App.name(App.page) }
    Column {
        anchors.centerIn: parent; spacing: 14; width: 460
        Icon { anchors.horizontalCenter: parent.horizontalCenter; name: App.page; size: 46; color: Theme.ico; weight: 1.2 }
        Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Ця вкладка ще переїжджає"; font.pixelSize: Theme.px(24, 21); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
        Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.35; color: Theme.muted
              text: "Поки що вона працює лише в старій програмі. Закрий цю («⏻» угорі меню), відкрий стару — усі пости й налаштування в них спільні." }
    }
}
