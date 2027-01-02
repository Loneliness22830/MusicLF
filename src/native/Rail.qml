import QtQuick
import QtQuick.Effects

// Меню: вузька смуга з іконками; наводиш — плавно розкривається з назвами. Вміст завжди повної ширини, тому нічого не стрибає.
// Вигляд за стилем: суцільна смуга, плитки з підписами (неон) або плаваюча панель (скло).
Item {
    id: rail
    readonly property bool tiles: Theme.nav === "tiles"
    readonly property bool afloat: Theme.nav === "float"
    readonly property real w0: tiles ? 96 : afloat ? 60 : 72      // ширина згорнутого
    readonly property real gap: afloat ? 12 : 0
    readonly property real mid: w0 / 2                             // вісь значків
    readonly property real w1: Theme.clay ? 210 : 200 + w0
    readonly property real tileH: Math.max(44, Math.min(54, (height - 116) / Math.max(1, App.info.pages.length) - 5))      // у низькому вікні плитки нижчі, щоб улізли всі
    width: w1 + gap
    property bool open: Theme.clayWide || hover.hovered && opened || askOff
    property bool opened: false
    property bool askOff: false
    property var st: ({})
    function load() { App.call("app", {op: "rail"}, r => { if (r.ok) st = r }, rail) }
    Component.onDestruction: App.cancelCalls(rail)
    Timer { interval: App.visualActive ? 15000 : 60000; running: App.foreground; repeat: true; triggeredOnStart: true; onTriggered: rail.load() }
    Connections { target: App; function onPageChanged() { if(App.visualActive)rail.load() } function onRefresh() { if(App.foreground)rail.load() } function onVisualActiveChanged() { if(App.visualActive)rail.load() } }

    Loader {x:panel.x;y:panel.y;width:panel.width;height:panel.height;z:-1;active:Theme.clay&&panel.visible;sourceComponent:Relief {tint:Theme.side;lower:Theme.mix(Theme.side,"#101e2a",.28);round:panel.radius;depth:5;stroke:Theme.railHair}}
    Rectangle {
        id: panel
        objectName:"navigationRail"
        x: rail.gap; y: rail.gap; height: parent.height - rail.gap * 2; clip: true; radius: Theme.r(rail.gap * 1.7)
        color: Theme.clay ? Theme.side : rail.afloat ? Theme.mix(Theme.side, Theme.pop, App.page === "standby" ? 1 : k) : Theme.side
        gradient:Theme.clay?clayRailGradient:null
        Gradient {id:clayRailGradient;GradientStop {position:0;color:Theme.mix(Theme.side,"#7894a9",.16)} GradientStop {position:1;color:Theme.mix(Theme.side,"#101e2a",.28)}}
        border.width:rail.afloat?1:0;border.color:Theme.clay?Theme.railHair:Theme.edge
        width: rail.open ? rail.w1 : rail.w0
        Behavior on width { NumberAnimation { duration: Theme.motion ? 210 : 0; easing.type: Easing.OutCubic } }
        HoverHandler { id: hover; onHoveredChanged: { if (hovered) { shut.stop(); wait.restart() } else { wait.stop(); shut.restart() } } }
        Timer { id: wait; interval: 90; onTriggered: rail.opened = true }
        Timer { id: shut; interval: 140; onTriggered: { rail.opened = false; rail.askOff = false } }
        readonly property real k: Math.max(0,Math.min(1,(width-rail.w0)/(rail.w1-rail.w0)))     // 0 — згорнуте, 1 — розкрите

        Rectangle { visible: Theme.nav === "rail" && !Theme.invert || rail.tiles; anchors.right: parent.right; width: 1; height: parent.height; color: Theme.railHair }

        // ⏻ над значком програми
        Rectangle {
            x: rail.mid - 16; y: 10; width: 32; height: 32; radius: Theme.r(16); visible: !rail.askOff
            color: offh.hovered ? Theme.a("#e5484d", .18) : "transparent"
            Icon { anchors.centerIn: parent; name: "power"; size: 17; weight: 1.9; color: offh.hovered ? "#ff7a7e" : Theme.railInk2 }
            HoverHandler { id: offh; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: rail.askOff = true }
        }
        Row {
            visible: rail.askOff; x: 10; y: 10; spacing: 5; height: 32
            Btn { text: Theme.clay ? "Рестарт" : "Перезапустити"; icon: "refresh"; pad: 9; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: { rail.askOff = false; backend.restart() } }
            Btn { text: "Вимкнути"; kind: "redfill"; pad: 9; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: backend.quit() }
            Btn { icon: "close"; kind: "ghost"; implicitWidth: 26; tip: "Нічого не робити"; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: rail.askOff = false }
        }

        Logo { x: rail.mid - 18; y: 54 }
        Column {
            x:rail.w0-6;y:53;opacity:panel.k;width:rail.w1-x-12
            Txt { width:parent.width;text: "Music L.F."; color: Theme.railInk; font.pixelSize: Theme.px(21, 16); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws }
            Txt { width:parent.width;text: App.info.chan || "панель каналу"; font.pixelSize: 12; color: Theme.railDim }
        }

        Flickable {
            id: scroll
            y: 108; width: rail.w1; height: panel.height - y - (mini.visible ? mini.height : 0); contentHeight: col.height + 20; clip: true; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: col
                width: rail.w1; spacing: rail.tiles ? 5 : 6
                Repeater {
                    model: App.info.pages
                    Rectangle {
                        id:navItem
                        required property var modelData
                        readonly property bool on: App.page === modelData.key
                        readonly property int count: (rail.st.counts || {})[modelData.key] || 0
                        readonly property bool bad: !!((rail.st.bad || {})[modelData.key])
                        x: rail.afloat ? 7 : 10; width: panel.width - x * 2; height: rail.tiles ? rail.tileH : rail.afloat ? 42 : 44; radius: Theme.r(11)
                        color: on ? Theme.railOn : itemh.hovered ? Theme.railHot : "transparent"
                        border.width: rail.tiles || (Theme.pulse && on) ? 1 : 0; border.color: Theme.pulse ? Theme.a(Theme.violet, .55) : on ? Theme.accent : Theme.railHair
                        Loader {anchors.fill:parent;active:Theme.clay && (navItem.on || itemh.hovered);sourceComponent:Relief {tint:navItem.color;round:navItem.radius;depth:2;inset:false}}
                        Rectangle {
                            visible: Theme.pulse && parent.on
                            anchors.verticalCenter: parent.verticalCenter; x: -10; width: 4; height: 25; radius: 2
                            color: Theme.accent2
                            Loader {
                                active: parent.visible && !Theme.lite; anchors.fill: parent; z: -1
                                sourceComponent: RectangularShadow { radius: 2; blur: 13; color: Theme.accent2 }
                            }
                        }
                        readonly property color hue: on ? Theme.railOnInk : Theme.railInk
                        Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 110 } }
                        Icon { id: ic; readonly property real y0: (rail.tileH - 38) / 2; x: rail.mid - parent.x - 11; y: rail.tiles ? y0 + 8 * panel.k : (parent.height - height) / 2; name: modelData.key; size: 22
                            scale: parent.on ? 1.08 : itemh.hovered ? 1.05 : 1
                            Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 185; easing.type: Easing.OutBack } }
                            color: rail.tiles && parent.on ? Theme.accent : parent.on ? Theme.railOnInk : Theme.clay ? Theme.railInk2 : itemh.hovered || Theme.invert ? Theme.railInk : Theme.ico }
                        Txt { visible: rail.tiles && opacity > .02; opacity: 1 - panel.k * 2; y: ic.y0 + 24; x: 1; width: rail.w0 - 22; horizontalAlignment: Text.AlignHCenter; text: modelData.name; font.pixelSize: 11; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9; elide: Text.ElideNone; color: parent.hue }
                        Rectangle { visible: parent.bad; x: ic.x + 14; y: 9; width: 8; height: 8; radius: Theme.r(4); color: Theme.bad; border.width: Theme.invert ? 1.5 : 0; border.color: Theme.side }
                        Rectangle { visible: modelData.key === "settings" && !!App.info.upd && !parent.bad; x: ic.x + 16; y: 8; width: 8; height: 8; radius: Theme.r(4); color: Theme.accent2; border.width: Theme.invert ? 1.5 : 0; border.color: Theme.side }
                        Item {
                            x:Theme.clay?rail.w0-12:rail.w0-18;width:Theme.clay?Math.max(0,navItem.width-x-8):180;height:parent.height;opacity:panel.k
                            Txt {width:Math.max(0,parent.width-(count>0?35:0));height:parent.height;text:modelData.name; font.pixelSize: Theme.px(17, 15); font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws; color: hue }
                            Rectangle { visible: count > 0; anchors { right: parent.right; rightMargin: 0; verticalCenter: parent.verticalCenter } width: Math.max(22, cn.implicitWidth + 13); height: 20; radius: Theme.r(10); color: Theme.accent2
                                Txt { id: cn; anchors.centerIn: parent; text: count; color: Theme.ink(Theme.accent2); font.pixelSize: 12; font.weight: 600 } }
                        }
                        HoverHandler { id: itemh; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: App.go(modelData.key) }
                        Accessible.role: Accessible.Button; Accessible.name: modelData.name
                    }
                }
                Item { width: 1; height: 12 }
                Column {
                    x:13;width:Theme.clay?rail.w1-26:246;spacing:9; opacity: panel.k; visible: opacity > .01
                    SysBox { width: parent.width; st: rail.st; onChanged: r => rail.st = r }
                }
            }
        }

        // музика з «Плеєра» — керувати можна звідусіль
        Item {
            id: mini
            readonly property var dk: App.deck
            readonly property var m: dk ? dk.track : null
            visible:!!m;width:rail.w1;height:Theme.clay?90:76;anchors.bottom:parent.bottom
            Rectangle { width: panel.width; height: 1; color: Theme.railHair }
            Rectangle { width: panel.width * (mini.dk && mini.dk.len ? mini.dk.pos / mini.dk.len : 0); height: 2; color: Theme.accent }
            Rectangle { x: rail.mid - 22; y: 16; width: 44; height: 44; radius: Theme.r(11); color: Theme.railHot
                RoundImg { anchors.fill: parent; radius: Theme.r(11); songTitle: mini.m && mini.m.t || ""; source: mini.dk ? mini.dk.currentCover : "" }
                Rectangle { anchors.fill: parent; radius: Theme.r(11); color: Qt.rgba(0, 0, 0, mh.hovered || !(mini.dk && mini.dk.playing) ? .5 : .12) }
                Icon { anchors.centerIn: parent; name: "note"; size: 19; color: "#fff"; visible: !(mini.dk && mini.dk.currentCover) && !mh.hovered && !!mini.dk && mini.dk.playing }
                Icon { anchors.centerIn: parent; name: mini.dk && mini.dk.activePlay ? "pause" : "play"; size: 20; color: "#fff"; visible: mh.hovered || !(mini.dk && mini.dk.playing) }
                HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: mini.dk.toggle() } }
            Column { x: rail.w0 - 2; y: 18; width:Theme.clay?rail.w1-rail.w0-12:104;opacity:panel.k; Txt { width: parent.width; text: mini.m ? mini.m.t : ""; color: Theme.railInk; font.pixelSize: 13; font.weight: 600 } Txt { width: parent.width; text: mini.m ? mini.m.a : ""; font.pixelSize: 12; color: Theme.railDim }
                TapHandler { onTapped: App.go("player") } }
            Row { x:Theme.clay?rail.w0:rail.w0+104;y:Theme.clay?52:22;opacity:panel.k; visible: opacity > .05; Repeater { model: [["prev", "Попередня"], ["next", "Наступна"], ["close", "Вимкнути музику"]]
                Rectangle { required property var modelData; width: 28; height: 32; radius: Theme.r(8); color: bh.hovered ? Theme.a(Theme.railInk, .1) : "transparent"; Icon { anchors.centerIn: parent; name: modelData[0]; size: modelData[0] === "close" ? 14 : 17; color: Theme.railInk2 }
                    HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: modelData[0] === "prev" ? mini.dk.prev() : modelData[0] === "next" ? mini.dk.next(false) : mini.dk.close() } Tip { text: modelData[1]; shown: bh.hovered } } } }
        }
    }
}
