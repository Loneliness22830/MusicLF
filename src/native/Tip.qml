import QtQuick

// Підказка при наведенні: з'являється із затримкою, над усім іншим
Item {
    id: tip
    property string text
    property bool shown: false
    property Item target: parent
    onShownChanged: if (shown && text) wait.restart(); else { wait.stop(); if (root.tipOwner === tip) root.tipOwner = null }
    Component.onDestruction: if (root.tipOwner === tip) root.tipOwner = null
    Timer { id: wait; interval: 550; onTriggered: root.tipOwner = tip }
}
