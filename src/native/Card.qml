import QtQuick

// Картка: рівний колір і тонка рамка, без тіней і заокруглень
Rectangle {
    property color from: Theme.card
    property color to: from
    property alias edge: card.border.color
    id: card
    color: from; border.width: 1; border.color: Theme.edge
}
