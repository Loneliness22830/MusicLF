import QtQuick

// «Що нового» — один раз після оновлення
Rectangle {
    id: nw
    signal gone()
    function close() { App.call("app", {op: "news_seen"}); gone() }
    color: Qt.rgba(0, 0, 0, .55); opacity: 0; focus: true
    Keys.onEscapePressed: close(); Keys.onReturnPressed: close()
    Component.onCompleted: opacity = 1
    Behavior on opacity { NumberAnimation { duration: Theme.motion ? 180 : 0 } }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true }
    Item {
        anchors.centerIn: parent; width: Math.min(560, parent.width - 60); height: col.height + 48
        Card { anchors.fill: parent; radius: 0; from: Theme.card; to: Theme.card }
        Column { id: col; x: 28; y: 24; width: parent.width - 56; spacing: 13
            Txt { text: "Що нового"; font.pixelSize: 26; font.family: Theme.head; font.capitalization: Font.AllUppercase; font.wordSpacing: 2; bottomPadding: 3 }
            Repeater { model: App.info.news
                Row { required property string modelData; width: col.width; spacing: 13
                    Rectangle { y: 7; width: 6; height: 6; radius: 0; color: Theme.accent }
                    Txt { width: parent.width - 19; text: modelData; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25; color: Theme.text2 } } }
            Item { width: 1; height: 2 }
            Btn { text: "Зрозуміло"; kind: "acc"; implicitHeight: 38; pad: 20; onClicked: nw.close() }
        }
    }
}
