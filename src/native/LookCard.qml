import QtQuick

// Мініатюра стилю в налаштуваннях: маленьке вікно програми його кольорами й формами
Rectangle {
    id: c
    property var m: ({})
    property bool on: false
    signal hit()
    readonly property real k: m.rk || 0
    readonly property bool upper: m.nav === "top"
    readonly property bool clay: m.deco === "clay"
    height: 168; radius: Theme.r(12); color: on ? Theme.a(Theme.accent, Theme.invert && !Theme.dark ? .45 : .16) : ch.hovered ? Theme.fill : Theme.box
    border.width: on ? 2 : 1; border.color: on ? Theme.link : Theme.line
    Rectangle {
        id: w
        x: 8; y: 8; width: parent.width - 16; height: 104; radius: Math.min(8, Theme.r(8)); color: c.m.bg; clip: true
        gradient:c.clay?clayMiniBg:null
        Gradient {id:clayMiniBg;GradientStop {position:0;color:Qt.lighter(c.m.bg || "#a9c0cb",1.12)} GradientStop {position:1;color:c.m.bg || "#a9c0cb"}}
        // фон стилю
        Repeater { model: c.m.back === 2 ? 26 : 0; Rectangle { required property int index; x: (index * 73 + 17) % w.width; y: (index * 41 + 9) % 104; width: index % 5 ? 1 : 2; height: width; radius: 1; color: "#cfe0f2"; opacity: .3 + index % 4 * .18 } }
        Repeater { model: c.m.back === 5 ? [[-.08, -.2, 62, "#8f93f2"], [.78, .02, 48, "#6d7cf0"], [.5, .45, 56, "#7fe0d6"], [.8, .72, 34, "#8a86f0"]] : []
            Rectangle { required property var modelData; x: w.width * modelData[0]; y: 104 * modelData[1]; width: modelData[2]; height: width; radius: width / 2; gradient: Gradient { GradientStop { position: 0; color: "#e8efff" } GradientStop { position: 1; color: modelData[3] } } opacity: .8 } }
        Rectangle { visible: c.m.back === 4 || c.m.back === 3; width: parent.width; height: parent.height; gradient: Gradient { GradientStop { position: c.m.back === 3 ? 1 : 0; color: Qt.alpha(c.m.accent, .22) } GradientStop { position: c.m.back === 3 ? .4 : 1; color: "transparent" } } }
        PulseWave { preview: true; visible: c.m.k === "pulse"; x: 72; y: 3; width: parent.width - 76; height: 28 }
        // меню
        Rectangle { visible: !c.upper; x: c.m.nav === "float" ? 5 : 0; y: x; width: c.m.nav === "tiles" ? 22 : 15; height: 104 - y * 2; radius: x; color: c.m.side
            Column { anchors.horizontalCenter: parent.horizontalCenter; y: 8; spacing: 5
                Repeater { model: 5; Rectangle { required property int index; width: c.m.nav === "tiles" ? 16 : 9; height: c.m.nav === "tiles" ? 12 : 9; radius: 3 * c.k; color: index === 1 ? c.m.ron : "transparent"; border.width: c.m.nav === "tiles" ? 1 : 0; border.color: c.m.edge
                    Rectangle { anchors.centerIn: parent; width: 5; height: 5; radius: 2.5 * c.k; color: parent.index === 1 ? c.m.ronInk : c.m.rdim } } } } }
        Rectangle { visible: c.upper; width: parent.width; height: 15; color: c.m.side
            Row { anchors.centerIn: parent; spacing: 7; Repeater { model: 5; Rectangle { required property int index; width: 17; height: 7; radius: 3.5; color: index === 1 && c.m.k !== "orbit" ? c.m.ron : "transparent"
                Rectangle { anchors.centerIn: parent; width: 11; height: 2; color: parent.index === 1 ? c.m.ronInk : c.m.rdim } Rectangle { visible: parent.index === 1 && c.m.k === "orbit"; y: 8; width: 17; height: 1.5; color: c.m.accent } } } } }
        // вміст
        Item { visible:!c.clay;x: c.upper ? 10 : c.m.nav === "tiles" ? 30 : 24; y: c.upper ? 21 : 9; width: w.width - x - 9; height: 104 - y - 8
            Text { text: c.m.hcaps ? "ЧЕРГА" : "Черга"; color: c.m.text; font.family: c.m.head; font.weight: c.m.hw; font.pixelSize: c.m.hcaps ? 17 : 13; textFormat: Text.PlainText }
            Rectangle { id: a1; y: 21; width: parent.width * .56; height: parent.height - 21; radius: 6 * c.k; color: c.m.card; border.width: 1; border.color: c.m.edge
                Column { x: 7; y: 7; spacing: 5; Repeater { model: 4; Row { required property int index; spacing: 5; Rectangle { width: 7; height: 7; radius: 2 * c.k; color: index === 0 ? c.m.accent : Qt.alpha(c.m.muted, .45) } Rectangle { y: 2.5; width: (a1.width - 30) * (1 - index % 3 * .2); height: 2; color: index === 0 ? c.m.text : c.m.muted } } } } }
            Rectangle { x: a1.width + 6; y: 21; width: parent.width - x; height: parent.height - 21; radius: 6 * c.k; color: c.m.card; border.width: 1; border.color: c.m.edge
                Row { x: 7; anchors.bottom: parent.bottom; anchors.bottomMargin: 21; spacing: 3; Repeater { model: [9, 15, 11, 20]; Rectangle { required property int modelData; required property int index; anchors.bottom: parent.bottom; width: 5; height: modelData; radius: 1.5 * c.k; color: index === 3 ? c.m.accent2 : c.m.accent } } }
                Rectangle { x: 7; anchors.bottom: parent.bottom; anchors.bottomMargin: 7; width: parent.width - 14; height: 9; radius: 3 * c.k; color: c.m.accent; Rectangle { anchors.centerIn: parent; width: parent.width * .5; height: 2; color: c.m.on } } } }
        Item {
            visible:c.clay;x:28;y:7;width:w.width-35;height:90
            Text {text:"Music L.F.";font.pixelSize:10;font.weight:700;color:c.m.text}
            Rectangle {
                id:miniHero;x:1;y:17;width:parent.width-3;height:31;radius:7;color:c.m.side
                Loader {anchors.fill:parent;active:c.clay;sourceComponent:Relief {tint:miniHero.color;round:miniHero.radius;depth:2}}
                Rectangle {x:5;anchors.verticalCenter:parent.verticalCenter;width:22;height:22;radius:11;color:c.m.accent
                    Icon {anchors.centerIn:parent;name:"player";size:13;color:c.m.on}}
                Rectangle {x:34;y:8;width:Math.max(4,parent.width-46);height:3;radius:1.5;color:c.m.rink}
                Rectangle {x:34;y:17;width:Math.max(4,(parent.width-46)*.62);height:7;radius:3.5;color:c.m.accent}
            }
            Row {
                x:1;y:55;width:parent.width-3;height:32;spacing:4
                Repeater {
                    model:["#9ec6cd","#c7dce3","#c0c3d9"]
                    Rectangle {id:miniMetric;required property string modelData;width:(parent.width-8)/3;height:31;radius:6;color:modelData
                        Loader {anchors.fill:parent;active:c.clay;sourceComponent:Relief {tint:miniMetric.color;round:miniMetric.radius;depth:1}}
                        Rectangle {x:5;y:5;width:9;height:8;radius:3;color:c.m.accent}
                        Rectangle {x:5;y:19;width:Math.max(5,parent.width*.5);height:4;radius:2;color:c.m.text}
                    }
                }
            }
        }
    }
    Row { x: 11; y: 118; spacing: 6; Txt { text: c.m.t; font.weight: 600; font.pixelSize: 14 } Icon { visible: c.on; name: "check"; size: 15; weight: 2.4; color: Theme.link; anchors.verticalCenter: parent.verticalCenter } }
    Txt { x: 11; y: 137; width: parent.width - 20; text: c.m.s; font.pixelSize: 12; color: Theme.muted }
    HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: c.hit() }
    Accessible.role: Accessible.RadioButton; Accessible.name: c.m.t || ""; Accessible.checked: on
}
