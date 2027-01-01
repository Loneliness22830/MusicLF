import QtQuick

// Щось робиться: затемнення з назвою дії й кроком
Rectangle {
    id: b
    property var job: null
    visible: !!job; color: Theme.a(Theme.bg, .72); z: 20
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true }
    Item {
        anchors.centerIn: parent; width: Math.min(430, parent.width - 40); height: 96
        Card { anchors.fill: parent; radius: Theme.r(13); from: Theme.pop; edge: Theme.line2 }
        Spin { x: 24; anchors.verticalCenter: parent.verticalCenter }
        Rectangle { visible: !!b.job && b.job.part !== undefined; x: 70; y: 78; width: parent.width - 94; height: 4; radius: Theme.r(2); color: Theme.a(Theme.text, .12); Rectangle { height: 4; radius: Theme.r(2); color: Theme.meter; width: parent.width * (b.job && b.job.part || 0); Behavior on width { enabled: Theme.motion; NumberAnimation { duration: 250 } } } }
        Column { x: 70; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 90; spacing: 4
            Txt { width: parent.width; text: b.job ? b.job.label : ""; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(22, 16) }
            Txt { width: parent.width; text: b.job ? (b.job.step || "").replace(/^[^\wа-яіїєґА-ЯІЇЄҐ«№]+/, "") : ""; color: Theme.muted; font.pixelSize: 13 } }
    }
}
