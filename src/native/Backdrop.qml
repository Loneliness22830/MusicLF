import QtQuick

// Фон вікна: у кожного стилю свій. Малюється відеокартою один раз і лежить готовим, тож нічого не займає.
Item {
    id: b
    property int mode: Theme.back
    Loader {
        active:Theme.clay && b.visible
        anchors.fill:parent
        sourceComponent:Item {
            Rectangle {
                anchors.fill:parent
                gradient:Gradient {
                    GradientStop {position:0;color:Theme.mix(Theme.bg,"#ffffff",Theme.dark?.06:.21)}
                    GradientStop {position:.48;color:Theme.bg}
                    GradientStop {position:1;color:Theme.mix(Theme.bg,"#233d50",Theme.dark?.12:.16)}
                }
            }
            Image {anchors.fill:parent;source:"claygrain.png";fillMode:Image.Tile;opacity:.13;visible:!Theme.eco && !Theme.lite;asynchronous:true;smooth:false}
            Rectangle {anchors.fill:parent;anchors.margins:10;radius:Theme.r(20);color:"transparent";border.width:1;border.color:Theme.a("#ffffff",Theme.dark?.10:.32)}
        }
    }
    Loader {
        active: visible && Theme.pulse && !Theme.lite && !Theme.eco
        width: parent.width; height: Math.min(490, parent.height)
        sourceComponent: Canvas {
            readonly property bool dark: Theme.dark
            onDarkChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                function halo(x, y, r, col, amount) {
                    const g = ctx.createRadialGradient(x, y, 0, x, y, r)
                    g.addColorStop(0, Qt.alpha(col, amount))
                    g.addColorStop(1, Qt.alpha(col, 0))
                    ctx.fillStyle = g
                    ctx.fillRect(0, 0, width, height)
                }
                halo(width*.24, -60, height, "#7f31fa", dark ? .23 : .15)
                halo(width*.53, -100, height*.77, "#ed219b", dark ? .14 : .10)
                halo(width*.84, -90, height*.88, "#00deff", dark ? .11 : .13)
            }
        }
    }
    ShaderEffect {
        anchors.fill: parent; visible: b.mode > 0 && !Theme.lite && !Theme.eco && status !== ShaderEffect.Error
        property real uMode: b.mode
        property real uDark: Theme.dark ? 1 : 0
        property vector2d uRes: Qt.vector2d(width, height)
        property color uBg: Theme.bg
        property color uA: Theme.accent
        property color uB: Theme.accent2
        fragmentShader: "back.frag.qsb"
        layer.enabled: true
    }
    // бруталізм: хрестик у кутку, як на плакаті
    Item { visible: Theme.look === "brut"; anchors { right: parent.right; top: parent.top; margins: 9 } width: 13; height: 13; opacity: .55
        Rectangle { anchors.centerIn: parent; width: 13; height: 1; color: Theme.text } Rectangle { anchors.centerIn: parent; width: 1; height: 13; color: Theme.text } }
}
