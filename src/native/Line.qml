import QtQuick
import QtQuick.Shapes

// Плавний графік із заливкою. pts — числа, tips — підписи до точок
Item {
    id: g
    property var pts: []
    property var tips: []
    property color ink: Theme.good
    readonly property var xy: pts.length > 1 ? App.scale(pts, width, 8, height - 4) : []
    readonly property string path: xy.length ? App.smooth(xy) : "M0,0"
    readonly property int at: hov.hovered && xy.length ? Math.max(0, Math.min(pts.length - 1, Math.round(hov.point.position.x / width * (pts.length - 1)))) : -1
    height: 90; width: parent ? parent.width : 0
    Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; visible: g.xy.length > 1
        ShapePath { strokeWidth: -1; fillGradient: LinearGradient { x1: 0; y1: 0; x2: 0; y2: g.height; GradientStop { position: 0; color: Theme.a(g.ink, .3) } GradientStop { position: 1; color: Theme.a(g.ink, 0) } } PathSvg { path: g.path + ` L${g.width},${g.height} L0,${g.height} Z` } }
        ShapePath { strokeColor: g.ink; strokeWidth: 1.8; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathSvg { path: g.path } } }
    HoverHandler { id: hov }
    Rectangle { visible: g.at >= 0; x: g.at >= 0 ? g.xy[g.at][0] : 0; width: 1; height: parent.height; color: Theme.line2 }
    Rectangle { visible: g.at >= 0; x: g.at >= 0 ? g.xy[g.at][0] - 4 : 0; y: g.at >= 0 ? g.xy[g.at][1] - 4 : 0; width: 9; height: 9; radius: 5; color: g.ink; border.color: Theme.card; border.width: 2 }
    Rectangle { visible: g.at >= 0; x: Math.max(0, Math.min(g.width - width, (g.at >= 0 ? g.xy[g.at][0] : 0) - width / 2)); y: -20; width: tt.implicitWidth + 16; height: 24; radius: 7; color: Theme.dark ? "#1b2437" : "#fff"; border.color: Theme.line2; z: 3; Txt { id: tt; anchors.centerIn: parent; text: g.at >= 0 ? g.tips[g.at] || String(g.pts[g.at]) : ""; font.pixelSize: 12; elide: Text.ElideNone } }
}
