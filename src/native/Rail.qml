import QtQuick
import QtQuick.Effects

// Меню: вузька смуга з іконками; наводиш — плавно розкривається з назвами. Вміст завжди повної ширини, тому нічого не стрибає.
Item {
    id: rail
    width: 272
    property bool open: hover.hovered && opened || askOff
    property bool opened: false
    property bool askOff: false
    property var st: ({})
    function load() { App.call("app", {op: "rail"}, r => { if (r.ok) st = r }) }
    Component.onCompleted: load()
    Timer { interval: 15000; running: backend.shown; repeat: true; triggeredOnStart: true; onTriggered: rail.load() }
    Connections { target: App; function onPageChanged() { rail.load() } function onRefresh() { rail.load() } }

    RectangularShadow { anchors.fill: panel; blur: 46; spread: -6; offset.x: 10; color: Qt.rgba(0, 0, 0, .75); opacity: (panel.width - 72) / 200; visible: opacity > 0 }
    Rectangle {
        id: panel
        height: parent.height; color: Theme.side; clip: true
        width: rail.open ? 272 : 72
        Behavior on width { NumberAnimation { duration: Theme.motion ? 210 : 0; easing.type: Easing.OutCubic } }
        HoverHandler { id: hover; onHoveredChanged: { if (hovered) { shut.stop(); wait.restart() } else { wait.stop(); shut.restart() } } }
        Timer { id: wait; interval: 90; onTriggered: rail.opened = true }
        Timer { id: shut; interval: 140; onTriggered: { rail.opened = false; rail.askOff = false } }
        readonly property real k: (width - 72) / 200     // 0 — згорнуте, 1 — розкрите

        // ⏻ над значком програми
        Rectangle {
            x: 20; y: 10; width: 32; height: 32; radius: 16; visible: !rail.askOff
            color: offh.hovered ? Theme.a("#e5484d", .18) : "transparent"
            Icon { anchors.centerIn: parent; name: "power"; size: 17; weight: 1.9; color: offh.hovered ? "#ff7a7e" : Theme.text2 }
            HoverHandler { id: offh; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: rail.askOff = true }
        }
        Row {
            visible: rail.askOff; x: 20; y: 10; spacing: 8; height: 32
            Txt { text: "Вимкнути програму?"; font.pixelSize: 13; font.weight: 600; height: parent.height }
            Btn { text: "Так"; kind: "redfill"; pad: 11; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: backend.quit() }
            Btn { text: "Ні"; pad: 10; implicitHeight: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: rail.askOff = false }
        }

        Rectangle {
            x: 18; y: 54; width: 36; height: 36; radius: 11; color: Theme.accent; clip: true
            Row { visible: !App.info.logo; anchors.centerIn: parent; spacing: 3
                Repeater { model: [9, 16, 12, 6]; Rectangle { required property int modelData; width: 3; height: modelData; radius: 1.5; color: Theme.on; anchors.verticalCenter: parent.verticalCenter } } }
            Image { id: logo; visible: false; anchors.fill: parent; source: App.info.logo; sourceSize: Qt.size(72, 72); fillMode: Image.PreserveAspectCrop }
            MultiEffect { visible: !!App.info.logo; anchors.fill: parent; source: logo; maskEnabled: true; maskSource: mask; maskThresholdMin: .5; maskSpreadAtMin: 1 }
            Item { id: mask; anchors.fill: parent; layer.enabled: true; visible: false; Rectangle { anchors.fill: parent; radius: 11 } }
        }
        Column {
            x: 66; y: 53; opacity: panel.k
            Txt { text: "Music L.F."; font.pixelSize: 16; font.weight: 700 }
            Txt { text: App.info.chan || "панель каналу"; font.pixelSize: 12; color: Theme.muted }
        }

        Flickable {
            id: scroll
            y: 108; width: 272; height: panel.height - y - (mini.visible ? mini.height : 0); contentHeight: col.height + 20; clip: true; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: col
                width: 272; spacing: 6
                Repeater {
                    model: App.info.pages
                    Rectangle {
                        required property var modelData
                        readonly property bool on: App.page === modelData.key
                        readonly property int count: (rail.st.counts || {})[modelData.key] || 0
                        readonly property bool bad: !!((rail.st.bad || {})[modelData.key])
                        x: 13; width: panel.width - 26; height: 46; radius: 11
                        color: on ? Theme.sel : itemh.hovered ? Theme.a(Theme.text, .06) : "transparent"
                        Behavior on color { ColorAnimation { duration: 110 } }
                        Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: modelData.key; size: 22; color: parent.on || itemh.hovered ? Theme.text : Theme.ico }
                        Rectangle { visible: parent.bad; x: 29; y: 9; width: 8; height: 8; radius: 4; color: Theme.bad; border.width: 1.5; border.color: Theme.side }
                        Rectangle { visible: modelData.key === "settings" && !!App.info.upd && !parent.bad; x: 29; y: 9; width: 8; height: 8; radius: 4; color: Theme.accent; border.width: 1.5; border.color: Theme.side }
                        Item {
                            x: 54; width: 180; height: parent.height; opacity: panel.k
                            Txt { height: parent.height; text: modelData.name; font.pixelSize: 15; font.weight: on ? 600 : 500; color: on ? Theme.text : Theme.text2 }
                            Rectangle { visible: count > 0; anchors { right: parent.right; rightMargin: 0; verticalCenter: parent.verticalCenter } width: Math.max(22, cn.implicitWidth + 13); height: 20; radius: 10; color: Theme.accent
                                Txt { id: cn; anchors.centerIn: parent; text: count; color: "#fff"; font.pixelSize: 12; font.weight: 600 } }
                        }
                        HoverHandler { id: itemh; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: App.go(modelData.key) }
                        Accessible.role: Accessible.Button; Accessible.name: modelData.name
                    }
                }
                Item { width: 1; height: 12 }
                Column {
                    x: 13; width: 246; spacing: 9; opacity: panel.k; visible: opacity > .01
                    Btn { width: parent.width; visible: !!App.info.upd; icon: "refresh"; text: "Є нова версія"; kind: "acc"; onClicked: App.askUpdate() }
                    Txt { text: "СИСТЕМА"; font.pixelSize: 11; font.weight: 700; font.letterSpacing: .8; color: Theme.muted; leftPadding: 8 }
                    Rectangle {
                        width: parent.width; height: rows.height + 8; radius: 11; color: Theme.dark ? Qt.rgba(0, 0, 0, .22) : Theme.fill
                        Column {
                            id: rows
                            x: 12; y: 4; width: parent.width - 24
                            Repeater {
                                model: rail.st.rows || []
                                Item {
                                    required property var modelData
                                    required property int index
                                    width: rows.width; height: 32
                                    Rectangle { visible: index > 0; width: parent.width; height: 1; color: Theme.line }
                                    Txt { height: parent.height; text: modelData[0]; font.pixelSize: 13; color: Theme.muted }
                                    Txt { anchors.right: parent.right; height: parent.height; width: Math.min(implicitWidth, parent.width - 90); text: modelData[1]; font.pixelSize: 13
                                          color: modelData[2] === "good" ? Theme.good : modelData[2] === "warn" ? Theme.warn : modelData[2] === "bad" ? Theme.bad : Theme.text }
                                }
                            }
                        }
                    }
                    Btn { width: parent.width; visible: rail.st.paused !== undefined; icon: rail.st.paused ? "" : "moon"; text: rail.st.paused ? "Увімкнути публікацію" : "Пауза на сьогодні"; kind: rail.st.paused ? "acc" : "solid"
                          tip: rail.st.paused ? "" : "Сьогодні з черги більше нічого не вийде, завтра публікація ввімкнеться сама"
                          onClicked: App.call("app", {op: rail.st.paused ? "resume" : "pause_today"}, r => { if (r.ok) rail.st = r }) }
                    Repeater {
                        model: (rail.st.events || []).slice(0, 4)
                        Row {
                            required property var modelData
                            x: 8; spacing: 8
                            Txt { text: modelData[0]; font.pixelSize: 12; color: Theme.faint }
                            Txt { text: modelData[2]; width: 190; font.pixelSize: 12; color: modelData[1] === "bad" ? Theme.bad : modelData[1] === "warn" ? Theme.warn : Theme.muted; wrapMode: Text.Wrap; maximumLineCount: 2 }
                        }
                    }
                }
            }
        }

        // музика з «Плеєра» — керувати можна звідусіль
        Item {
            id: mini
            readonly property var dk: App.deck
            readonly property var m: dk ? dk.track : null
            visible: !!m; width: 272; height: 76; anchors.bottom: parent.bottom
            Rectangle { width: panel.width; height: 1; color: Theme.line }
            Rectangle { width: panel.width * (mini.dk && mini.dk.len ? mini.dk.pos / mini.dk.len : 0); height: 2; color: Theme.accent }
            Rectangle { x: 14; y: 16; width: 44; height: 44; radius: 11; color: Theme.fill
                RoundImg { anchors.fill: parent; radius: 11; source: mini.m ? mini.m.c : "" }
                Rectangle { anchors.fill: parent; radius: 11; color: Qt.rgba(0, 0, 0, mh.hovered || !(mini.dk && mini.dk.playing) ? .5 : .12) }
                Icon { anchors.centerIn: parent; name: "note"; size: 19; color: "#fff"; visible: !(mini.m && mini.m.c) && !mh.hovered && !!mini.dk && mini.dk.playing }
                Icon { anchors.centerIn: parent; name: mini.dk && mini.dk.playing ? "pause" : "play"; size: 20; color: "#fff"; visible: mh.hovered || !(mini.dk && mini.dk.playing) }
                HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: mini.dk.toggle() } }
            Column { x: 70; y: 18; width: 104; opacity: panel.k; Txt { width: parent.width; text: mini.m ? mini.m.t : ""; font.pixelSize: 13; font.weight: 600 } Txt { width: parent.width; text: mini.m ? mini.m.a : ""; font.pixelSize: 12; color: Theme.muted }
                TapHandler { onTapped: App.go("player") } }
            Row { x: 176; y: 22; opacity: panel.k; visible: opacity > .05; Repeater { model: [["prev", "Попередня"], ["next", "Наступна"], ["close", "Вимкнути музику"]]
                Rectangle { required property var modelData; width: 28; height: 32; radius: 8; color: bh.hovered ? Theme.a(Theme.text, .1) : "transparent"; Icon { anchors.centerIn: parent; name: modelData[0]; size: modelData[0] === "close" ? 14 : 17; color: Theme.text2 }
                    HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: modelData[0] === "prev" ? mini.dk.prev() : modelData[0] === "next" ? mini.dk.next(false) : mini.dk.close() } Tip { text: modelData[1]; shown: bh.hovered } } } }
        }
    }
}
