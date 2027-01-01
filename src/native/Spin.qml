import QtQuick
import QtQuick.Shapes

Item {
    id: s
    objectName: "loadingSpinner"
    readonly property bool spinning: s.visible && Theme.motion
    width: 26; height: 26
    Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: Theme.meter; strokeWidth: 3; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 13; centerY: 13; radiusX: 11; radiusY: 11; startAngle: 0; sweepAngle: 270 } }
        RotationAnimator on rotation { running: s.spinning; loops: Animation.Infinite; from: 0; to: 360; duration: 900 } }
}
