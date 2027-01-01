import QtQuick

// Сигнал каналу: від домашньої точки по світу розходяться промені. Спокійно — по кілька, коли вийшов пост — усі разом.
Item {
    id: b
    property var g
    readonly property var cities: [[-0.1, 51.5], [55.3, 25.2], [-74, 40.7], [18.4, -33.9], [139.7, 35.7], [-9.1, 38.7], [77.2, 28.6], [-43.2, -22.9], [18.1, 59.3], [31.2, 30], [-79.4, 43.7],
        [103.8, 1.3], [2.3, 48.9], [3.4, 6.5], [-22, 64.1], [69.2, 41.3], [12.5, 41.9], [36.8, -1.3], [-99.1, 19.4], [28.9, 41], [151.2, -33.9], [-3.7, 40.4]]
    readonly property real each: .9          // як часто вирушає новий промінь, с
    readonly property real since: g.t - g.burst
    function rad(p) { return Qt.vector2d(p[0] * g.rad, p[1] * g.rad) }
    Repeater { model: Theme.highDetail ? b.cities.length : 11
        ShaderEffect {
            required property int index
            anchors.fill: parent; visible: !b.g.interacting && b.g.qualityStep<2 && uP > 0 && uP < 2.8
            opacity: b.g.still || b.since < 5.5 ? 1 : Math.min(1, (b.since - 5.5) / 1.4)
            property real uP: b.g.still ? .35 + .6 * (index * 37 % 10) / 10 : b.since < 5.5 ? (b.since - index * 7 % 11 / 16) / 1.6 : (b.g.t + index * b.each) % (b.cities.length * b.each) / 2.3
            property real uR: b.g.radius
            property real uFlat: b.g.flat ? 1 : 0
            property real uW: b.g.radius * .045
            property vector2d uC: Qt.vector2d(b.g.cx, b.g.cy)
            property vector2d uRot: Qt.vector2d(b.g.lon * b.g.rad, b.g.lat * b.g.rad)
            property vector2d uA: b.rad(b.g.pin)
            property vector2d uB: b.rad(b.cities[Theme.highDetail ? index : index * 2])
            property color uAcc: Theme.nightAccent
            mesh: GridMesh { resolution: Qt.size(Theme.highDetail ? 40 : 24, 1) }
            vertexShader: "arc.vert.qsb"; fragmentShader: "arc.frag.qsb"
        } }
}
