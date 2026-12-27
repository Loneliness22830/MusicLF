import QtQuick
import "icons.js" as Icons

Image {
    property string name
    property color color: Theme.text
    property real size: 18
    property real weight: Theme.look === "orbit" || Theme.look === "future" ? 1.4 : 1.7
    readonly property bool tiny: Screen.devicePixelRatio < 1      // масштаб 60–90 %: малюємо вдвічі більшим і плавно зменшуємо, інакше лінії розмиті
    readonly property int px: Math.ceil(size * Screen.devicePixelRatio) * (tiny ? 2 : 1)
    width: size; height: size; sourceSize: Qt.size(px, px)
    source: name ? Icons.uri(name, color, weight) : ""
    fillMode: Image.PreserveAspectFit; smooth: true; mipmap: tiny
}
