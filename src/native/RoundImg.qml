import QtQuick
import QtQuick.Effects

// Картинка із заокругленими кутами
Item {
    id: r
    // Ключ задають лише для аудіо, звичайні фото й кадри відео без змін.
    property string songTitle
    property alias source: im.source
    property real radius: Theme.r(8)
    property int mode: Image.PreserveAspectCrop
    property bool soft: false      // розмита — як тло картки
    readonly property bool ready: im.status === Image.Ready
    readonly property real ratio: im.implicitWidth ? im.implicitHeight / im.implicitWidth : 1
    readonly property bool wide: im.implicitWidth > im.implicitHeight
    Loader {
        anchors.fill: parent
        active: Theme.pulse && !!r.songTitle && !r.ready && im.status !== Image.Loading && r.visible && (!Theme.lite || r.width >= 100)
        sourceComponent: PulseCover { title: r.songTitle; corner: r.radius }
    }
    Image { id: im; anchors.fill: parent; visible: false; asynchronous: true; fillMode: r.mode; mipmap: !Theme.eco; cache: !Theme.eco; sourceSize.width: Math.ceil(Math.max(r.width, r.height) * Screen.devicePixelRatio) }
    Item { id: mask; anchors.fill: parent; visible: false; layer.enabled: true; Rectangle { anchors.fill: parent; radius: r.radius } }
    MultiEffect { anchors.fill: parent; source: im; visible: r.ready; maskEnabled: true; maskSource: mask; maskThresholdMin: .5; maskSpreadAtMin: 1; autoPaddingEnabled: false; blurEnabled: r.soft; blur: 1; blurMax: 64 }
}
