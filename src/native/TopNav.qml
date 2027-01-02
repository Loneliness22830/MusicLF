import QtQuick
import QtQuick.Effects

// Меню вгорі (стилі «Орбіта», «Океан», «Сутінки»): вкладки в рядок, праворуч — музика, стан програми й вимкнення
Item {
    id: nav
    height: Theme.navTop
    property var st: ({})
    property bool askOff: false
    property bool sys: false
    readonly property bool lines: Theme.look === "orbit"          // підкреслена вкладка чи «пігулка»
    readonly property var dk: App.deck
    readonly property var song: dk ? dk.track : null
    readonly property bool wide: probe.width <= width - brand.width - tail.width - 60
    readonly property bool bad: { const b = st.bad || {}; return Object.keys(b).some(k => b[k]) }
    property real now: Date.now()
    function load() { App.call("app", {op: "rail"}, r => { if (r.ok) st = r }, nav) }
    Component.onDestruction: App.cancelCalls(nav)
    Timer { interval: App.visualActive ? 15000 : 60000; running: App.foreground; repeat: true; triggeredOnStart: true; onTriggered: nav.load() }
    Timer { interval: 1000; running: App.visualActive && nav.lines; repeat: true; onTriggered: nav.now = Date.now() }
    Connections { target: App; function onPageChanged() { if(App.visualActive)nav.load(); nav.sys = false } function onRefresh() { if(App.foreground)nav.load() } function onVisualActiveChanged() { if(App.visualActive){nav.now=Date.now();nav.load()} } }

    Rectangle { id: bar; anchors.fill: parent; color: Theme.side; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.railHair } MouseArea { anchors.fill: parent; hoverEnabled: true } }
    Loader { anchors.fill: bar; z: -1; active: Theme.deco === "shadow" && !Theme.lite; sourceComponent: RectangularShadow { blur: 22; offset.y: 5; color: Qt.rgba(0, .04, .12, .28) } }

    Row {
        id: brand
        x: 20; height: parent.height; spacing: 12
        Logo { size: 32; anchors.verticalCenter: parent.verticalCenter }
        Txt { visible: nav.width > 1120; height: parent.height; text: App.info.name; font.pixelSize: nav.lines ? 19 : 17; font.family: Theme.head; font.weight: Theme.hw; color: Theme.railInk }
    }

    // скільки зайняли б вкладки з назвами
    Row { id: probe; visible: false; spacing: 4; Repeater { model: App.info.pages; Txt { required property var modelData; text: modelData.name; font.pixelSize: 13; font.family: Theme.label; font.weight: Theme.lw; leftPadding: 13; rightPadding: 13 } } }

    Row {
        id: tabs
        height: parent.height; spacing: 4
        x: Math.max(brand.x + brand.width + 18, Math.min((nav.width - width) / 2, nav.width - tail.width - width - 30))
        Repeater {
            model: App.info.pages
            Item {
                id: tab
                required property var modelData
                readonly property bool on: App.page === modelData.key
                readonly property int count: (nav.st.counts || {})[modelData.key] || 0
                readonly property bool bad: !!((nav.st.bad || {})[modelData.key]) || (modelData.key === "settings" && !!App.info.upd)
                width: nav.wide || on ? tx.implicitWidth + 26 + (nav.wide ? 0 : 24) : 40; height: nav.height
                Rectangle { visible: !nav.lines; anchors.centerIn: parent; width: parent.width; height: 32; radius: 16
                    color: tab.on ? Theme.railOn : th.hovered ? Theme.railHot : "transparent"; border.width: 1; border.color: tab.on ? Theme.a(Theme.accent, .8) : Theme.railHair
                    Behavior on color { enabled: Theme.motion; ColorAnimation { duration: 130 } } }
                Rectangle {
                    visible: nav.lines; scale: tab.on ? 1 : 0
                    Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 165; easing.type: Easing.OutCubic } }
                    anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 9 } width: parent.width - 24; height: 2; radius: 1; color: Theme.accent }
                Icon {
                    visible: !nav.wide; scale: tab.on || th.hovered ? 1.08 : 1
                    Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                    x: tab.on ? 12 : 10; anchors.verticalCenter: parent.verticalCenter; name: tab.modelData.key; size: 20; color: tab.on ? Theme.railOnInk : th.hovered ? Theme.railInk : Theme.railInk2 }
                Txt { id: tx; visible: nav.wide || tab.on; x: nav.wide ? 13 : 38; height: parent.height; text: tab.modelData.name; font.pixelSize: 13; font.family: Theme.label; font.weight: Theme.lw; elide: Text.ElideNone
                      color: tab.on ? Theme.railOnInk : th.hovered ? Theme.railInk : nav.lines ? Theme.railDim : Theme.railInk2 }
                Rectangle { visible: tab.bad; x: parent.width - 11; y: 15; width: 7; height: 7; radius: 4; color: tab.modelData.key === "settings" ? Theme.accent2 : Theme.bad }
                HoverHandler { id: th; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.go(tab.modelData.key) }
                Tip { text: (nav.wide ? "" : tab.modelData.name) + (tab.count ? (nav.wide ? "" : ": ") + tab.count : ""); shown: th.hovered }
                Accessible.role: Accessible.Button; Accessible.name: tab.modelData.name
            }
        }
    }

    Row {
        id: tail
        anchors { right: parent.right; rightMargin: 14 } height: parent.height; spacing: 6
        // музика з «Плеєра»
        Row { visible: !!nav.song && !nav.askOff; height: parent.height; spacing: 7
            Rectangle { width: 36; height: 36; radius: Theme.r(9); anchors.verticalCenter: parent.verticalCenter; color: Theme.railHot
                RoundImg { anchors.fill: parent; radius: parent.radius; source: nav.song ? nav.song.c : "" }
                Rectangle { anchors.fill: parent; radius: parent.radius; color: Qt.rgba(0, 0, 0, .42) }
                Icon { anchors.centerIn: parent; name: nav.dk && nav.dk.activePlay ? "pause" : "play"; size: 17; color: "#fff" }
                HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: nav.dk.toggle() } }
            Column { visible: nav.width > 1500; anchors.verticalCenter: parent.verticalCenter; width: 120; Txt { width: 120; text: nav.song ? nav.song.t : ""; font.pixelSize: 12; font.weight: 600; color: Theme.railInk }
                Rectangle { width: 120; height: 3; radius: 2; color: Theme.railHair; Rectangle { height: 3; radius: 2; color: Theme.accent; width: parent.width * (nav.dk && nav.dk.len ? nav.dk.pos / nav.dk.len : 0) } } TapHandler { onTapped: App.go("player") } }
            Key { icon: "next"; tip: "Наступна"; onHit: nav.dk.next(false) }
            Key { icon: "close"; small: true; tip: "Вимкнути музику"; onHit: nav.dk.close() } }
        Column { visible: nav.lines && nav.width > 1250 && !nav.askOff; anchors.verticalCenter: parent.verticalCenter; rightPadding: 6
            Txt { anchors.right: parent.right; anchors.rightMargin: 6; text: { const d = new Date(nav.now); return App.p2(d.getHours()) + ":" + App.p2(d.getMinutes()) + ":" + App.p2(d.getSeconds()) } font.pixelSize: 19; font.weight: 300; color: Theme.railInk } }
        Key { visible: !nav.askOff; icon: "info"; tip: nav.sys ? "" : "Стан програми"; dot: nav.bad || !!App.info.upd; onHit: { nav.load(); nav.sys = !nav.sys } }
        Key { visible: !nav.askOff; icon: "power"; tip: "Перезапустити або вимкнути"; onHit: nav.askOff = true }
        Row { visible: nav.askOff; height: parent.height; spacing: 8
            Btn { text: "Перезапустити"; icon: "refresh"; implicitHeight: 30; anchors.verticalCenter: parent.verticalCenter; onClicked: { nav.askOff = false; backend.restart() } }
            Btn { text: "Вимкнути"; kind: "redfill"; implicitHeight: 30; anchors.verticalCenter: parent.verticalCenter; onClicked: backend.quit() }
            Btn { icon: "close"; implicitHeight: 30; implicitWidth: 30; tip: "Нічого не робити"; anchors.verticalCenter: parent.verticalCenter; onClicked: nav.askOff = false } }
    }
    component Key: Rectangle { id: ky; property string icon; property string tip; property bool dot: false; property bool small: false; signal hit()
        width: small ? 26 : 34; height: 34; radius: Theme.r(10); anchors.verticalCenter: parent ? parent.verticalCenter : undefined; color: kh.hovered ? Theme.railHot : "transparent"
        Icon { anchors.centerIn: parent; name: ky.icon; size: ky.small ? 13 : 18; color: kh.hovered ? Theme.railInk : Theme.railInk2 }
        Rectangle { visible: ky.dot; x: 22; y: 5; width: 7; height: 7; radius: 4; color: Theme.accent2 }
        HoverHandler { id: kh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: ky.hit() } Tip { text: ky.tip; shown: kh.hovered } }

    // стан програми: випадає під меню
    MouseArea { visible: nav.sys; y: nav.height; width: nav.width; height: root.height; onClicked: nav.sys = false; onWheel: nav.sys = false }
    Rectangle { visible: nav.sys; anchors { right: parent.right; rightMargin: 14 } y: nav.height + 8; width: 286; height: sb.height + 28; radius: Theme.r(13); color: Theme.pop; border.color: Theme.line2
        MouseArea { anchors.fill: parent; hoverEnabled: true }
        SysBox { id: sb; x: 14; y: 14; width: parent.width - 28; st: nav.st; ink: Theme.text; dim: Theme.muted; hair: Theme.line; onChanged: r => nav.st = r } }
}
