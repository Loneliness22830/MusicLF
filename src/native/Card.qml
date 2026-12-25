import QtQuick
import QtQuick.Shapes

// Картка: діагональний перехід кольору й тонка рамка
Item {
    id: card
    property real radius: 13
    property color from: Theme.dark ? Qt.rgba(30/255, 43/255, 68/255, .92) : "#ffffff"
    property color to: Theme.dark ? Qt.rgba(13/255, 19/255, 33/255, .94) : "#f6f9fe"
    property color border: Theme.line
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: card.border; strokeWidth: 1
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: Math.min(card.width, card.height * 1.2); y2: card.height
                GradientStop { position: 0; color: card.from }
                GradientStop { position: .75; color: card.to }
            }
            PathRectangle { x: .5; y: .5; width: card.width - 1; height: card.height - 1; radius: card.radius }
        }
    }
}
