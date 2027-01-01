import QtQuick

// Дві статичні текстури. У русі змінюються лише поворот, масштаб і висота стовпчиків.
Item {
    id: art
    required property bool playing
    required property bool quiet
    required property bool success
    required property bool error
    readonly property bool spinning: art.playing && !art.quiet && Theme.motion
    objectName: "lockArtwork"
    property real unit: width / 450
    property real beat: 0
    readonly property real corner: Theme.r(20) * unit
    readonly property color primary: Theme.nightAccent
    readonly property color second: Theme.nightAccent2
    readonly property color flare: Theme.look === "pulse" ? Theme.pink : primary
    readonly property color signalColor: error ? Theme.bad : success ? Theme.good : primary

    function hit() {
        if (Theme.motion) kick.restart()
    }
    NumberAnimation { id: kick; target: art; property: "beat"; from: 1; to: 0; duration: Theme.motion ? 420 : 0; easing.type: Easing.OutCubic }
    onPrimaryChanged: repaint()
    onSecondChanged: repaint()
    onFlareChanged: repaint()
    onCornerChanged: repaint()
    function repaint() {
        if (sky) sky.requestPaint()
        if (record) record.requestPaint()
    }

    Canvas {
        id: sky
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            if (width < 2 || height < 2) return
            const c = getContext("2d")
            c.reset()
            const k = art.unit, x = width/2, y = height*.51
            c.beginPath()
            c.roundedRect(0, 0, width, height, art.corner, art.corner)
            c.clip()
            c.fillStyle = "#09081b"
            c.fillRect(0, 0, width, height)
            function bloom(a, b, r, color, strength) {
                const g = c.createRadialGradient(a,b,0,a,b,r)
                g.addColorStop(0, Qt.alpha(color,strength))
                g.addColorStop(1, Qt.alpha(color,0))
                c.fillStyle = g
                c.fillRect(0,0,width,height)
            }
            bloom(x*.72,y*.78,340*k,art.primary,.79)
            bloom(x*.43,y*1.25,200*k,art.flare,.77)
            bloom(x*1.54,y*.89,222*k,art.second,.68)
            c.fillStyle = "#ffffff"
            for (let i=1; i<130; i++) {
                c.globalAlpha = .12 + (i%6)*.09
                c.beginPath()
                c.arc((i*37+i*i*7)%521/521*width, (i*119+i*i*3)%677/677*height, (i%8 ? .7 : 1.3)*k, 0, Math.PI*2)
                c.fill()
            }
            c.globalAlpha = 1
            c.translate(x,y)
            c.scale(k,k)
            for (let i=0; i<3; i++) {
                c.beginPath()
                c.arc(0,0,170+i*19,0,Math.PI*2)
                c.lineWidth = .8
                c.strokeStyle = Qt.rgba(1,1,1,.24-i*.06)
                c.stroke()
            }
            // Зорі з чотирма променями.
            for (const star of [[-149,-117,8],[155,-84,5],[134,121,9],[-175,70,4],[-95,165,5],[89,-165,5]]) {
                const a = star[0], b = star[1], r = star[2]
                c.beginPath()
                c.moveTo(a,b-r)
                c.quadraticCurveTo(a,b,a+r,b)
                c.quadraticCurveTo(a,b,a,b+r)
                c.quadraticCurveTo(a,b,a-r,b)
                c.quadraticCurveTo(a,b,a,b-r)
                c.fill()
            }
        }
    }

    Item {
        id: disc
        width: 302 * art.unit; height: width
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height*.51 - height/2
        scale: (art.success ? 1.1 : 1) + art.beat*.026
        Behavior on scale { enabled: art.success && Theme.motion; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        Canvas {
            id: record
            anchors.fill: parent
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                if (width < 2) return
                const c = getContext("2d")
                c.reset()
                c.translate(width/2,height/2)
                c.scale(width/302,height/302)
                const tau = 2*Math.PI
                function circle(r, fill, line, stroke) {
                    c.beginPath()
                    c.arc(0,0,r,0,tau)
                    if (fill) { c.fillStyle = fill; c.fill() }
                    if (line) { c.strokeStyle = line; c.lineWidth = stroke; c.stroke() }
                }
                const rim = c.createLinearGradient(-110,-110,110,110)
                rim.addColorStop(0,"#ffefff")
                rim.addColorStop(.28,art.flare)
                rim.addColorStop(.74,art.second)
                rim.addColorStop(1,"#ffffff")
                circle(149,"#060611",rim,1.8)
                circle(144,"#121023","#43405c",1)
                // Два широкі відблиски та вузькі кольорові промені на вінілі.
                const beam = c.createConicalGradient(0,0,.48)
                for (let n=0; n<2; ++n) {
                    const offset = n*.5
                    beam.addColorStop(offset,"#070713")
                    beam.addColorStop(offset+.08,"#17152c")
                    beam.addColorStop(offset+.145,"#454361")
                    beam.addColorStop(offset+.164,n ? art.flare : art.second)
                    beam.addColorStop(offset+.19,"#41425a")
                    beam.addColorStop(offset+.26,"#141427")
                    beam.addColorStop(offset+.32,"#080814")
                    beam.addColorStop(offset+.43,"#27253a")
                }
                beam.addColorStop(1,"#070713")
                c.globalAlpha=.69
                circle(142,beam)
                c.globalAlpha=1
                for(let i=0;i<47;i++) {
                    circle(140-i*1.81,null,i%11===0 ? "#80000010" : i%3 ? "#27ffffff" : "#4a00000f", i%11===0 ? 1.9 : .72)
                }
                circle(54,"#0b0b1a","#736f8e",.8)
                const label = c.createLinearGradient(-35,-38,42,40)
                label.addColorStop(0,art.second)
                label.addColorStop(.46,art.primary)
                label.addColorStop(1,art.flare)
                circle(50,label)
                circle(44,null,"#80ffffff",.9)
                circle(7,"#100d22","#bbffffff",1.5)
                for (let i=0; i<7; ++i) {
                    const h = [5,10,15,8,12,7,4][i]
                    c.fillStyle = "#e6ffffff"
                    c.fillRect((i-3)*4.8-1.2,-24-h/2,2.4,h)
                }
                for (let r=23;r<=30;r+=3.5) {
                    c.beginPath(); c.arc(0,0,r,1.02,2.12)
                    c.lineWidth=1; c.strokeStyle="#ccffffff"; c.stroke()
                }
            }
            RotationAnimator on rotation {
                running: art.spinning
                from: 0; to: 360; duration: 38000; loops: Animation.Infinite
            }
        }
    }

    Row {
        x: 28*art.unit; y: 25*art.unit; spacing: 12*art.unit
        Logo { size: 36*art.unit }
        Txt {
            width: art.width - 110*art.unit; height: 36*art.unit
            text: App.info.name || "Music L.F."; color: "#ffffff"
            font.family: Theme.head; font.weight: Theme.hw
            font.capitalization: Theme.hcaps; font.pixelSize: Theme.px(31,21)*art.unit
        }
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height - 88*art.unit
        height: 54*art.unit; spacing: 4*art.unit
        Repeater {
            model: 49
            Rectangle {
                required property int index
                readonly property real a: Math.abs(index-24)/24
                width: 3*art.unit; radius: width/2; anchors.verticalCenter: parent.verticalCenter
                readonly property real level: (1-a*.85)*(.5+.5*Math.cos(index*2.17))*(.58+.42*Math.sin(index*.51))
                height: art.unit*(4 + (art.quiet ? 4 : 32)*level + 16*art.beat*(1-a))
                color: art.error || art.success ? art.signalColor : Theme.mix(art.flare, art.second, index/48)
                opacity: .98-.54*a
            }
        }
    }
}
