import QtQuick
import QtQuick.Shapes

// Екран PIN: жива звукова хвиля, назва й поле. Хвиля підстрибує на кожну цифру, на помилці червоніє.
Rectangle {
    id: lk
    color: Theme.bg
    property int wait: 0
    property bool busy: false
    property bool opening: false
    property string err
    readonly property real u: Math.max(.74, Math.min(1.5, width / 1360, height / 860))
    readonly property int n: pin.text.length
    readonly property bool ready: n >= 4 && !busy && wait <= 0
    readonly property string note: wait > 0 ? "Забагато спроб. Зачекай " + wait + " с" : err
    onActiveFocusChanged: if (activeFocus) pin.forceActiveFocus()
    function go() {
        if (busy || wait > 0 || opening) return
        if (n < 4) { fail("У PIN щонайменше 4 цифри"); return }
        busy = true; err = ""
        App.call("app", {op: "pin", pin: pin.text}, r => {
            busy = false; pin.text = ""
            if (r.open) { opening = true; leave.start() } else { wait = r.wait || 0; fail(r.text || "Не вдалося перевірити PIN") }
        })
    }
    function fail(t) { err = t; wv.hit(); red.restart(); shake.restart() }
    Timer { running: lk.wait > 0; interval: 1000; repeat: true; onTriggered: { lk.wait--; if (lk.wait <= 0) lk.err = "" } }
    Timer { id: leave; interval: Theme.motion ? 430 : 1; onTriggered: root.locked = false }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true; onPressed: pin.forceActiveFocus(); onPositionChanged: wv.woke = wv.t }

    // м'яке сяйво за хвилею
    Shape { anchors.fill: parent; opacity: lk.opening ? 0 : 1; Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 400 } }
        ShapePath { strokeWidth: -1
            fillGradient: RadialGradient { centerX: lk.width / 2; centerY: lk.height * .39; focalX: centerX; focalY: centerY; centerRadius: lk.width * .42
                GradientStop { position: 0; color: Theme.a(Theme.mix(Theme.accent, Theme.badInk, wv.alarm), Theme.dark ? .2 : .13) } GradientStop { position: 1; color: "transparent" } }
            PathRectangle { width: lk.width; height: lk.height } } }

    Item {
        id: wv
        readonly property int cnt: 73
        readonly property real step: lk.width / cnt
        property real t: 0
        property real at: -9                 // коли натиснули останню цифру
        property real woke: 0                // останній рух: за три хвилини тиші хвиля завмирає й не займає процесор
        property real alarm: 0               // 1 — щойно помилка
        property real force: lk.opening ? 1.7 : lk.wait > 0 ? .22 : 1
        function hit() { if (Theme.motion) { at = t; woke = t } }
        width: parent.width; height: 250 * lk.u; y: lk.height * .37 - height / 2; opacity: lk.opening ? 0 : 1
        Behavior on force { enabled: Theme.motion; NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 420; easing.type: Easing.InQuad } }
        NumberAnimation { id: red; target: wv; property: "alarm"; from: 1; to: 0; duration: 1100; easing.type: Easing.InQuad }
        Timer { property real last: 0; interval: 33; repeat: true; running: Theme.motion && wv.t - wv.woke < 180 && backend.shown && root.visibility !== Window.Minimized; onRunningChanged: last = 0
            onTriggered: { const now = Date.now(); if (last) wv.t += Math.min(100, now - last) / 1000; last = now } }
        // де зараз хвиля від натиснутої цифри: біжить від середини до країв
        readonly property real age: t - at
        readonly property real jump: age >= 0 && age < 2.4 ? Math.exp(-age * 2.6) : 0
        readonly property color hi: Theme.dark ? Theme.mix(Theme.accent, "#ffffff", .5) : Theme.accent
        readonly property color lo: Theme.dark ? Theme.accent : Theme.mix(Theme.accent, "#ffffff", .45)
        Repeater { model: wv.cnt
            Rectangle {
                required property int index
                readonly property real c: Math.abs(index - 36) / 36
                readonly property real env: Math.exp(-c * c * 5.5)
                readonly property real v: .16 + .84 * Math.abs(Math.sin(index * .53 + wv.t * .55) * .5 + Math.sin(index * 1.21 + 1 - wv.t * .8) * .32 + Math.sin(index * 2.3 + wv.t * 1.3) * .18)
                readonly property real wave: wv.jump > .004 ? wv.jump * Math.exp(-Math.pow((c - wv.age * 1.1) / .16, 2)) : 0
                readonly property real k: Math.min(1, (env * v * (1 + wv.jump * .35) + wave * .5) * Math.min(1, wv.force))
                x: wv.step * (index + .5) - width / 2; width: wv.step * .48; radius: width / 2
                height: Math.max(width, wv.height * k * Math.max(1, wv.force)); y: (wv.height - height) / 2
                opacity: Math.min(1, Math.max(.08, 1 - c * 1.02) + wave * .6)
                color: wv.alarm > 0 ? Theme.mix(Theme.mix(wv.lo, wv.hi, k), Theme.badInk, wv.alarm) : Theme.mix(wv.lo, wv.hi, k)
            } }
    }

    Column {
        id: box
        anchors.horizontalCenter: parent.horizontalCenter; y: lk.height * .6; width: 330 * lk.u; opacity: lk.opening ? 0 : 1
        Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 260 } }
        Txt { width: parent.width; bottomPadding: 24 * lk.u; horizontalAlignment: Text.AlignHCenter; text: App.info.name; font.pixelSize: 32 * lk.u; font.weight: 700; font.letterSpacing: -.6 }
        Rectangle {
            id: pill
            width: parent.width; height: 56 * lk.u; radius: height / 2; color: Theme.field; border.width: 1.5
            border.color: lk.note ? Theme.badInk : pin.activeFocus ? Theme.accent : Theme.line2
            Behavior on border.color { ColorAnimation { duration: 160 } }
            // цифри видно лише крапками
            TextInput {
                id: pin
                anchors.fill: parent; opacity: 0; echoMode: TextInput.NoEcho; activeFocusOnTab: true
                property int was: 0
                inputMethodHints: Qt.ImhDigitsOnly | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText; validator: RegularExpressionValidator { regularExpression: /[0-9]{0,12}/ }
                enabled: lk.wait <= 0 && !lk.opening; onEnabledChanged: if (enabled) forceActiveFocus()
                onTextEdited: lk.err = ""
                onTextChanged: { if (text.length > was) wv.hit(); was = text.length }
                Keys.onReturnPressed: lk.go(); Keys.onEnterPressed: lk.go(); Keys.onEscapePressed: clear()
                Accessible.role: Accessible.EditableText; Accessible.name: "PIN"; Accessible.passwordEdit: true
            }
            Txt { visible: !lk.n; anchors.centerIn: parent; text: "Введи PIN"; color: Theme.muted; font.pixelSize: 15.5 * lk.u }
            Row { anchors.centerIn: parent
                Repeater { model: 12
                    Item { required property int index; readonly property bool on: index < lk.n; width: on ? 20 * lk.u : 0; height: 12 * lk.u
                        Behavior on width { enabled: Theme.motion; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
                        Rectangle { anchors.centerIn: parent; width: 11 * lk.u; height: width; radius: width / 2; color: Theme.text; scale: parent.on ? 1 : 0; Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 170; easing.type: Easing.OutBack } } } } } }
            Rectangle {
                anchors { right: parent.right; rightMargin: 7 * lk.u; verticalCenter: parent.verticalCenter }
                width: 42 * lk.u; height: width; radius: width / 2; color: gh.hovered ? Qt.lighter(Theme.accent, 1.14) : Theme.accent
                opacity: lk.ready || lk.busy ? 1 : 0; visible: opacity > 0
                Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 150 } }
                Icon { visible: !lk.busy; anchors.centerIn: parent; name: "back"; rotation: 180; size: 20 * lk.u; weight: 2.1; color: Theme.on }
                Rectangle { visible: lk.busy; anchors.centerIn: parent; width: 8 * lk.u; height: width; radius: width / 2; color: Theme.on }
                HoverHandler { id: gh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: lk.go() }
                Accessible.role: Accessible.Button; Accessible.name: "Увійти"
            }
        }
        Txt { width: parent.width + 80; x: -40; topPadding: 13 * lk.u; horizontalAlignment: Text.AlignHCenter; text: lk.note || " "; color: Theme.badInk; font.pixelSize: 14 * lk.u; font.weight: 500 }
    }
    SequentialAnimation { id: shake; loops: 2
        NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 9; duration: 50 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: -9; duration: 60 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 } }
}
