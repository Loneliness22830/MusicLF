import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import QtQuick.Effects

Window {
    id: root
    property var tipOwner: null
    property bool locked: App.info.pin
    readonly property bool playerFocusActive: App.playerFocus
    property int beforeFullscreen: Window.Windowed
    // Let hidden ListViews cancel pending delegate incubation before releasing
    // the page. A tray toggle during a fresh playlist load is safe and cheap.
    property bool pageRetained: backend.shown
    Timer { id: releasePage; interval:100; onTriggered: if(!backend.shown)root.pageRetained=false }
    function enterFullscreen(player) {
        if (locked || !backend.shown || setup.active || news.active || upd.active) return
        if (visibility !== Window.FullScreen) {
            beforeFullscreen = visibility === Window.Maximized ? Window.Maximized : Window.Windowed
            if (beforeFullscreen === Window.Maximized)
                App.setPref("geom",Object.assign({},App.pref("geom",{}),{max:true}))
            else
                App.setPref("geom",{x:root.x,y:root.y,width:root.width,height:root.height,max:false})
        }
        App.playerFocus = player && App.page === "player"
        visibility = Window.FullScreen
    }
    function exitFullscreen() {
        App.playerFocus = false
        if (visibility === Window.FullScreen || visibility === Window.Minimized)
            visibility = beforeFullscreen
    }
    function fullscreenToggle() {
        if (visibility === Window.FullScreen) exitFullscreen()
        else enterFullscreen(App.page === "player")
    }
    onLockedChanged: if (locked && App.playerFocus) exitFullscreen()
    onVisibilityChanged: {
        if (App.playerFocus && root.visibility !== Window.FullScreen && root.visibility !== Window.Minimized && root.visibility !== Window.Hidden)
            App.playerFocus = false
    }
    readonly property bool foreground: backend.shown && visibility !== Window.Minimized && visibility !== Window.Hidden
    onForegroundChanged: App.foreground = foreground
    readonly property bool animationActive: foreground && active
    onAnimationActiveChanged: App.visualActive = animationActive
    readonly property bool screenReady: locked ? pinScreen.status === Loader.Ready
                                              : pages.status === Loader.Ready && (!setup.active || setup.status === Loader.Ready)
    title: "Music L.F."
    minimumWidth: 980; minimumHeight: 640
    onWidthChanged: App.viewportWidth = width
    color: Theme.bg
    onClosing: e => { e.accepted = false; backend.hideWindow() }

    Rectangle { anchors.fill: parent; visible: App.page === "standby" && Theme.nav === "float"; color: Theme.night }
    Loader { anchors.fill: parent; active: backend.shown && App.page !== "standby" && !root.locked && !App.playerFocus; source: "Backdrop.qml" }

    Loader {
        id: pages
        anchors { fill: parent; leftMargin: App.playerFocus ? 0 : Theme.navLeft; topMargin: App.playerFocus ? 0 : Theme.navTop }
        active: !root.locked && root.pageRetained
        visible: backend.shown      // immediately hidden, released after pending delegates cancel
        source: App.ready[App.page] || "Soon.qml"
        property int lastTab: -1
        transform: pageMotion.offset
        Reveal { id: pageMotion; panel: pages; ms: 205 }
        onLoaded: {
            const tab = App.info.pages.findIndex(p => p.key === App.page)
            const direction = lastTab < 0 ? 0 : Math.sign(tab - lastTab)
            pageMotion.play(direction * 15, direction ? 0 : 9)
            lastTab = tab
        }
    }

    // меню: смуга, плитки чи панель ліворуч — або рядок угорі
    Loader { objectName: "mainRail"; active: backend.shown && !root.locked && !App.playerFocus && Theme.nav !== "top"; height: parent.height; z: 20; sourceComponent: Rail { height: root.height } }
    Loader { objectName: "mainTopNav"; active: backend.shown && !root.locked && !App.playerFocus && Theme.nav === "top"; width: parent.width; z: 20; sourceComponent: TopNav { width: root.width } }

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
    Loader { id: pinScreen; anchors.fill: parent; active: root.locked && backend.shown; source: "Lock.qml"; z: 40; onLoaded: item.forceActiveFocus() }

    // Програвачі створюються лише при першому відтворенні; App відстежує аудіовиходи.
    Loader { id: sound; active: false; source: "Sound.qml" }
    Loader { id: deck; active: false; source: "Deck.qml"; onLoaded: App.deck = item }
    Connections {
        target: App
        function onTogglePlayerFocus() { if (App.playerFocus) root.exitFullscreen(); else root.enterFullscreen(true) }
        function onClosePlayerFocus() { if (App.playerFocus) root.exitFullscreen() }
        function onPageChanged() { if (App.playerFocus && App.page !== "player") root.exitFullscreen() }
        function onPlaySong(url) { if (App.deck) App.deck.pause(); sound.active = true; sound.item.toggle(url) }
        function onPlayList(list, at, key) { App.stopSounds(); App.pauseVideos(); deck.active = true; deck.item.start(list, at, key) }
        function onStopSounds() { if (sound.item) sound.item.stop() }
        function onToast(text, kind) { toast.say(text, kind) }
        function onUndoOffer(u) { undo.offer(u) }
    }
    Connections {
        target: backend
        function onShownChanged() {
            if (backend.shown) {releasePage.stop();root.pageRetained=true}
            else {if(App.playerFocus)App.playerFocus=false;releasePage.restart()}
        }
        function onAnswer(id, json) { App.answered(id, json) }
        function onOpenPage(k) { if (App.info.pages.some(x => x.key === k)) App.go(k) }
        function onEngineReady() { App.refresh() }
        function onNotice(text, kind) { App.toast(text, kind) }
    }

    // «Скасувати»: 10 секунд після видалення, зміни часу, порядку чи підпису
    Rectangle {
        id: undo
        property var u: null
        property real rest: 1
        property real expires: 0
        property real lifetime: 10000
        function syncProgress() {
            run.stop()
            if (!u) return
            const left = Math.max(0, expires-Date.now())
            if (left <= 0) { u = null; return }
            rest = left/lifetime
            if (Theme.motion) { run.from = rest; run.duration = left; run.start() }
        }
        function offer(x) {
            u = x; lifetime = Math.max(1, Number(x.sec || 10)*1000)
            expires = Date.now()+lifetime
            expiry.interval = Math.round(lifetime); expiry.restart()
            syncProgress(); toast.opacity = 0
        }
        onUChanged: if (!u) { run.stop(); expiry.stop() }
        readonly property bool motion: Theme.motion
        onMotionChanged: if (u) syncProgress()
        Timer { id: expiry; onTriggered: undo.u = null }
        function back() { const id = u.id; run.stop(); u = null; App.freeFiles(); App.call("un", {op: "do", id: id}, () => App.refresh()) }
        z: 59; visible: opacity > 0; opacity: u && !root.locked ? 1 : 0; anchors.horizontalCenter: parent.horizontalCenter; y: root.height - height - (u ? 26 : 12)
        Behavior on opacity { NumberAnimation { duration: Theme.motion ? 170 : 0 } } Behavior on y { NumberAnimation { duration: Theme.motion ? 200 : 0; easing.type: Easing.OutCubic } }
        width: ur.width + 26; height: 52; radius: Theme.r(14); color: Theme.pop; border.color: Theme.line2; clip: true
        MouseArea { id: um; anchors.fill: parent; hoverEnabled: true }
        Row { id: ur; x: 18; height: parent.height; spacing: 12
            Txt { id: kt; height: parent.height; width: Math.min(implicitWidth, root.width * .55); text: undo.u ? undo.u.text : keep; property string keep; Connections { target: undo; function onUChanged() { if (undo.u) kt.keep = undo.u.text } } font.pixelSize: 14; font.weight: 500 }
            Btn { anchors.verticalCenter: parent.verticalCenter; kind: "acc"; icon: "undo"; text: "Скасувати"; implicitHeight: 34; tip: "Ctrl+Z"; onClicked: undo.back() }
            Btn { anchors.verticalCenter: parent.verticalCenter; width: 30; kind: "ghost"; icon: "close"; onClicked: { run.stop(); undo.u = null } } }
        Rectangle { anchors.bottom: parent.bottom; height: 3; width: parent.width * undo.rest; color: Theme.accent }
        NumberAnimation { id: run; target: undo; property: "rest"; to: 0; duration: 10000 }
    }
    Shortcut { sequence: "Ctrl+Z"; enabled: !!undo.u && !(root.activeFocusItem && root.activeFocusItem.cursorPosition !== undefined); onActivated: undo.back() }

    // перезапуск: ця копія ще на екрані, нова завантажується у фоні
    Busy { anchors.fill: parent; z: 58; job: backend.restarting ? {label: "Оновлюю вікно", step: "Music L.F. залишається відкритою"} : null }

    Rectangle {
        id: toast
        property string kind
        function say(t, k) { msg.text = t; kind = k || ""; opacity = 1; y = root.height - height - 26 - (undo.u ? 62 : 0); off.interval = kind === "error" ? 6500 : 3800; off.restart() }
        z: 60; anchors.horizontalCenter: parent.horizontalCenter; y: root.height - height - 12
        width: Math.min(msg.implicitWidth + 36, root.width * .7); height: msg.height + 24; radius: Theme.r(11); border.width: Theme.invert ? 1 : 0; border.color: Theme.dark ? Theme.edge : "#0a0a0a"
        color: kind === "error" ? Theme.danger : kind === "warn" ? Theme.warn : Theme.text
        opacity: 0; visible: opacity > 0
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 165 } }
        Behavior on y { enabled: Theme.motion; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Txt { id: msg; anchors.centerIn: parent; width: Math.min(implicitWidth, root.width * .7 - 36); wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; font.weight: 500
              color: toast.kind === "error" ? "#fff" : toast.kind === "warn" ? "#0a0a0a" : Theme.bg }
        Timer { id: off; onTriggered: toast.opacity = 0 }
        TapHandler { onTapped: toast.opacity = 0 }
    }

    Rectangle {
        id: tipBox
        readonly property var own: root.tipOwner && root.tipOwner.target
        readonly property point at: own ? own.mapToItem(null, own.width / 2, own.height) : Qt.point(0, 0)
        visible: !!own && !!root.tipOwner.text; z: 70
        width: Math.min(tipText.implicitWidth, 330) + 24; height: tipText.height + 15; radius: Theme.r(9)
        x: Math.max(8, Math.min(root.width - width - 8, at.x - width / 2))
        y: at.y + height + 14 > root.height ? at.y - (own ? own.height : 0) - height - 8 : at.y + 8
        color: Theme.mix(Theme.night, Theme.paper, .05); border.color: Theme.nightEdge
        Txt { id: tipText; x: 12; y: 7; width: Math.min(implicitWidth, 330); text: root.tipOwner ? root.tipOwner.text : ""; font.pixelSize: 13; wrapMode: Text.Wrap; elide: Text.ElideNone; color: Theme.paper }
    }

    // Клавіші Fn/Media: Windows надсилає медіакоманди навіть коли вікно сховане.
    // Реєстрація існує лише доки є поточна пісня; звичайні F9–F11 не перехоплюємо.
    readonly property bool mediaActive: !!App.deck && !!App.deck.track && !root.locked && !backend.restarting
    onMediaActiveChanged: backend.setMediaKeysActive(mediaActive)
    function mediaCommand(action) {
        if (!mediaActive) return
        switch (action) {
        case "toggle": App.deck.toggle(); break
        case "play": App.deck.play(); break
        case "pause": App.deck.pause(); break
        case "next": App.stopSounds(); App.pauseVideos(); App.deck.next(false); break
        case "prev": App.stopSounds(); App.pauseVideos(); App.deck.prev(); break
        case "stop": App.deck.stop(); break
        }
    }
    Connections { target: backend; function onMediaKey(action) { root.mediaCommand(action) } }
    Shortcut { sequence: "Toggle Media Play/Pause"; enabled: root.mediaActive && backend.registeredMediaKeys.indexOf("toggle") < 0; onActivated: root.mediaCommand("toggle"); autoRepeat: false }
    Shortcut { sequence: "Media Play"; enabled: root.mediaActive; onActivated: root.mediaCommand("play"); autoRepeat: false }
    Shortcut { sequence: "Media Pause"; enabled: root.mediaActive; onActivated: root.mediaCommand("pause"); autoRepeat: false }
    Shortcut { sequence: "Media Next"; enabled: root.mediaActive && backend.registeredMediaKeys.indexOf("next") < 0; onActivated: root.mediaCommand("next"); autoRepeat: false }
    Shortcut { sequence: "Media Previous"; enabled: root.mediaActive && backend.registeredMediaKeys.indexOf("prev") < 0; onActivated: root.mediaCommand("prev"); autoRepeat: false }
    Shortcut { sequence: "Media Stop"; enabled: root.mediaActive && backend.registeredMediaKeys.indexOf("stop") < 0; onActivated: root.mediaCommand("stop"); autoRepeat: false }
    Shortcut { sequence: "Alt+Left"; enabled: !App.playerFocus; onActivated: App.back() }
    Shortcut { sequence: "F11"; onActivated: root.fullscreenToggle(); autoRepeat: false }
    Shortcut { sequence: "Escape"; enabled: root.visibility === Window.FullScreen; onActivated: root.exitFullscreen(); autoRepeat: false }
    Component.onCompleted: { App.visualActive = animationActive; const p = App.info.memory ? App.pref("page", App.info.start) : App.info.start; App.page = App.info.pages.some(x => x.key === p) ? p : App.info.pages[0].key }
}
