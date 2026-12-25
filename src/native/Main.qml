import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import QtQuick.Effects

Window {
    id: root
    property var tipOwner: null
    property bool locked: App.info.pin
    title: "Music L.F."
    minimumWidth: 980; minimumHeight: 640
    color: Theme.bg
    onClosing: e => { e.accepted = false; backend.hideWindow() }

    // фон: глибокий темний із синім сяйвом
    Shape {
        anchors.fill: parent
        visible: App.page !== "standby" || root.locked
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient { centerX: root.width * .54; centerY: root.height * .46; focalX: centerX; focalY: centerY; centerRadius: root.width * .55
                GradientStop { position: 0; color: Theme.a(Theme.dark ? "#1e58aa" : "#3d78f5", Theme.dark ? .24 : .14) } GradientStop { position: 1; color: "transparent" } }
            PathRectangle { width: root.width; height: root.height }
        }
    }

    Loader {
        id: pages
        anchors { fill: parent; leftMargin: 72 }
        active: !root.locked && backend.shown      // вікно сховане в трей — сторінка не тримається в пам'яті
        source: App.ready[App.page] || "Soon.qml"
        opacity: 0
        onLoaded: { opacity = 0; y0.y = 10; show.restart() }
        transform: Translate { id: y0 }
        ParallelAnimation {
            id: show
            NumberAnimation { target: pages; property: "opacity"; to: 1; duration: Theme.motion ? 220 : 0; easing.type: Easing.OutCubic }
            NumberAnimation { target: y0; property: "y"; to: 0; duration: Theme.motion ? 260 : 0; easing.type: Easing.OutCubic }
        }
    }

    Rail { id: rail; visible: !root.locked; height: parent.height; z: 20 }

    Loader { id: news; anchors.fill: parent; active: !root.locked && !setup.on && !upd.on && backend.shown && App.info.news.length > 0 && !done; property bool done: false; source: "News.qml"; z: 45; focus: active; onLoaded: item.forceActiveFocus() }
    Connections { target: news.item; function onGone() { news.done = true } }
    // нова версія: вікно з'являється, коли відкрили програму чи перейшли на іншу вкладку, а не посеред роботи
    Loader { id: upd; property bool on; anchors.fill: parent; active: on && !root.locked && !setup.on && backend.shown; source: "Update.qml"; z: 46; focus: active; onLoaded: item.forceActiveFocus()
        function ask() { if (backend.shown && !setup.on && !news.active && App.info.upd && App.info.upd.show) on = true } }
    Connections { target: upd.item; function onGone() { upd.on = false } }
    Connections { target: App; function onAskUpdate() { upd.on = true } function onPageChanged() { upd.ask() } }
    Connections { target: backend; function onShownChanged() { upd.ask() } }
    // перший запуск: дані вводяться один раз
    Loader { id: setup; property bool on: App.info.setup; property string only; anchors.fill: parent; active: on && !root.locked && backend.shown; z: 38; focus: active; Component.onCompleted: on = App.info.setup
        source: "Setup.qml"; onLoaded: { item.only = only; item.forceActiveFocus() } }
    Connections { target: setup.item; function onGone() { setup.on = false; App.refresh() } }
    Connections { target: App; function onAskSetup(k) { setup.only = k; setup.on = true } }
    Loader { anchors.fill: parent; active: root.locked && backend.shown; source: "Lock.qml"; z: 40; onLoaded: item.forceActiveFocus() }

    // звук: QtMultimedia завантажується лише тоді, коли вперше щось вмикають
    Loader { id: sound; active: false; source: "Sound.qml" }
    Loader { id: deck; active: false; source: "Deck.qml"; onLoaded: App.deck = item }
    Connections {
        target: App
        function onPlaySong(url) { if (App.deck) App.deck.pause(); sound.active = true; sound.item.toggle(url) }
        function onPlayList(list, at, key) { App.stopSounds(); App.pauseVideos(); deck.active = true; deck.item.start(list, at, key) }
        function onStopSounds() { if (sound.item) sound.item.stop() }
        function onToast(text, kind) { toast.say(text, kind) }
    }
    Connections {
        target: backend
        function onAnswer(id, json) { App.answered(id, json) }
        function onOpenPage(k) { if (App.info.pages.some(x => x.key === k)) App.go(k) }
        function onEngineReady() { App.refresh() }
        function onNotice(text, kind) { App.toast(text, kind) }
    }

    Rectangle {
        id: toast
        property string kind
        function say(t, k) { msg.text = t; kind = k || ""; opacity = 1; y = root.height - height - 26; off.interval = kind === "error" ? 6500 : 3800; off.restart() }
        z: 60; anchors.horizontalCenter: parent.horizontalCenter; y: root.height - height - 12
        width: Math.min(msg.implicitWidth + 36, root.width * .7); height: msg.height + 22; radius: 11
        color: kind === "error" ? "#c93c41" : kind === "warn" ? Theme.warn : Theme.text
        opacity: 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 180 } }
        Behavior on y { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Txt { id: msg; anchors.centerIn: parent; width: Math.min(implicitWidth, root.width * .7 - 36); wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; font.weight: 500
              color: toast.kind === "error" ? "#fff" : toast.kind === "warn" ? "#1b1300" : Theme.bg }
        Timer { id: off; onTriggered: toast.opacity = 0 }
        TapHandler { onTapped: toast.opacity = 0 }
    }

    Rectangle {
        id: tipBox
        readonly property var own: root.tipOwner && root.tipOwner.target
        readonly property point at: own ? own.mapToItem(null, own.width / 2, own.height) : Qt.point(0, 0)
        visible: !!own && !!root.tipOwner.text; z: 70
        width: Math.min(tipText.implicitWidth, 330) + 24; height: tipText.height + 15; radius: 9
        x: Math.max(8, Math.min(root.width - width - 8, at.x - width / 2))
        y: at.y + height + 14 > root.height ? at.y - (own ? own.height : 0) - height - 8 : at.y + 8
        color: Theme.dark ? "#1b2437" : "#ffffff"; border.color: Theme.line2
        Txt { id: tipText; x: 12; y: 7; width: Math.min(implicitWidth, 330); text: root.tipOwner ? root.tipOwner.text : ""; font.pixelSize: 13; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.text2 }
    }

    Shortcut { sequences: ["Media Play", "Media Pause", "Toggle Media Play/Pause"]; enabled: !!App.deck; onActivated: App.deck.toggle() }
    Shortcut { sequence: "Media Next"; enabled: !!App.deck; onActivated: App.deck.next(false) }
    Shortcut { sequence: "Media Previous"; enabled: !!App.deck; onActivated: App.deck.prev() }
    Shortcut { sequence: "Alt+Left"; onActivated: App.back() }
    Shortcut { sequence: "F11"; onActivated: root.visibility = root.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen }
    Shortcut { sequence: "Escape"; enabled: root.visibility === Window.FullScreen; onActivated: root.visibility = Window.Windowed }
    Component.onCompleted: { const p = App.info.memory ? App.pref("page", App.info.start) : App.info.start; App.page = App.info.pages.some(x => x.key === p) ? p : App.info.pages[0].key }
}
