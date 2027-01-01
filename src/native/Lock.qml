import QtQuick
import QtQuick.Window

// Клавіатура та екранні кнопки використовують одне приховане поле й ту саму перевірку.
Rectangle {
    id: lk
    objectName: "pinScreen"
    color: Theme.bg
    property int wait: 0
    property bool busy: false
    property bool opening: false
    property string err
    readonly property real u: Math.max(.8, Math.min(1.36, width/1140, height/708))
    readonly property int n: pin.text.length
    readonly property bool editable: !busy && wait <= 0 && !opening
    readonly property bool ready: n >= 4 && editable
    readonly property string note: wait > 0 ? "Забагато спроб. Зачекай " + wait + " с" : err
    readonly property bool moving: Theme.motion && visible && backend.shown && root.visibility !== Window.Minimized
    readonly property color ink: opening ? Theme.goodInk : note ? Theme.badInk : Theme.link

    function go() {
        if (!editable) return
        if (n < 4) { fail("Введи щонайменше 4 цифри"); return }
        busy = true
        err = ""
        App.call("app", {op: "pin", pin: pin.text}, r => {
            pin.clear()
            if (r.open) {
                opening = true
                leave.start()
            } else {
                wait = r.wait || 0
                fail(r.text || "Не вдалося перевірити PIN")
            }
            busy = false
        })
    }
    function fail(message) {
        err = message
        if (moving) shake.restart()
    }
    function press(key) {
        if (!editable) return
        pin.forceActiveFocus()
        if (key === "enter") { go(); return }
        err = ""
        if (key === "erase") pin.text = pin.text.slice(0,-1)
        else if (n < pin.maximumLength) pin.text += key
        pin.cursorPosition = n
    }
    onActiveFocusChanged: if (activeFocus && editable) pin.forceActiveFocus()
    Timer {
        running: lk.wait > 0; interval: 1000; repeat: true
        onTriggered: { lk.wait--; if (lk.wait === 0) lk.err = "" }
    }
    Timer { id: leave; interval: lk.moving ? 350 : 1; onTriggered: root.locked = false }
    Timer { id: rest; running: true; interval: 45000 }
    Backdrop { anchors.fill: parent }
    MouseArea {
        anchors.fill: parent
        onPressed: if (lk.editable) pin.forceActiveFocus()
        onWheel: e => e.accepted = true
    }
    TextInput {
        id: pin
        objectName: "pinInput"
        opacity: 0; echoMode: TextInput.NoEcho; maximumLength: 12
        inputMethodHints: Qt.ImhDigitsOnly | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
        validator: RegularExpressionValidator { regularExpression: /[0-9]{0,12}/ }
        enabled: lk.editable; focus: true; activeFocusOnTab: true
        onEnabledChanged: if (enabled) forceActiveFocus()
        onTextChanged: {
            if (lk.editable) {
                lk.err = ""
                rest.restart()
                if (text && lk.moving) art.hit()
            }
        }
        Keys.onReturnPressed: lk.go()
        Keys.onEnterPressed: lk.go()
        Keys.onEscapePressed: { clear(); lk.err = "" }
        Accessible.role: Accessible.EditableText
        Accessible.name: "PIN-код"
        Accessible.passwordEdit: true
    }

    Card {
        id: shell
        anchors.centerIn: parent
        width: Math.round(922*lk.u); height: Math.round(566*lk.u)
        radius: Theme.r(26)*lk.u
        from: Theme.pop
        to: Theme.mix(Theme.pop,Theme.bg,.24)
        property real arrival: 1
        property real exitProgress: 0
        opacity: arrival * (1-exitProgress)
        scale: .975 + .025*arrival + .026*exitProgress
        Component.onCompleted: if (lk.moving) enterShell.start()
        NumberAnimation {
            id: enterShell
            target: shell; property: "arrival"; from: 0; to: 1
            duration: 330; easing.type: Easing.OutCubic
            onStopped: shell.arrival = 1
        }
        NumberAnimation {
            running: lk.opening && lk.moving
            target: shell; property: "exitProgress"; from: 0; to: 1
            duration: 350; easing.type: Easing.InCubic
        }
        LockArt {
            id: art
            x: 10*lk.u; y: x; width: Math.round(450*lk.u); height: parent.height - y*2
            playing: lk.moving && rest.running
            quiet: lk.wait > 0; success: lk.opening; error: !!lk.note
        }
        Item {
            id: form
            x: art.x + art.width; width: shell.width - x; height: shell.height
            readonly property real k: lk.u
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 37*form.k; width: 52*form.k; height: width; radius: Theme.r(18)*form.k
                color: Theme.a(lk.ink,.13); border.color: Theme.a(lk.ink,.3)
                Icon {
                    anchors.centerIn: parent; size: 26*form.k; color: lk.ink; weight: 1.8
                    name: lk.opening ? "check" : lk.wait > 0 ? "clock" : "lock"
                    scale: lk.opening ? 1.25 : 1
                    Behavior on scale { enabled: lk.moving; NumberAnimation { duration: 190; easing.type: Easing.OutBack } }
                }
            }
            Txt {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                y: 98*form.k; height: 42*form.k
                text: lk.opening ? "Вхід дозволено" : lk.busy ? "Перевірка…" : "Введи PIN-код"
                font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps
                font.pixelSize: Theme.px(38,28)*form.k; font.wordSpacing: Theme.ws
            }
            Row {
                id: dots
                anchors.horizontalCenter: parent.horizontalCenter
                y: 152*form.k; height: 28*form.k
                Repeater {
                    model: 12
                    Item {
                        required property int index
                        readonly property bool filled: lk.opening || index < lk.n
                        height: dots.height; width: index < Math.max(4,lk.n) ? 26*form.k : 0
                        Behavior on width { enabled: lk.moving; NumberAnimation { duration: 105; easing.type: Easing.OutCubic } }
                        Rectangle {
                            anchors.centerIn: parent
                            width: 12*form.k; height: width; radius: width/2
                            border.width: 1.5; border.color: lk.note ? lk.ink : Theme.a(Theme.muted,.67)
                            color: "transparent"; visible: parent.width > 0
                            Rectangle {
                                anchors.fill: parent; radius: width/2; color: lk.ink
                                scale: parent.parent.filled && parent.visible ? 1 : 0
                                Behavior on scale { enabled: lk.moving; NumberAnimation { duration: 155; easing.type: Easing.OutBack } }
                            }
                        }
                    }
                }
            }
            Grid {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 202*form.k; columns: 3; spacing: 10*form.k
                Repeater {
                    model: ["1","2","3","4","5","6","7","8","9","erase","0","enter"]
                    Rectangle {
                        id: pad
                        required property string modelData
                        objectName: "pinKey_" + modelData
                        readonly property bool enter: modelData === "enter"
                        readonly property bool erase: modelData === "erase"
                        readonly property bool hot: hover.hovered && enabled
                        enabled: enter ? lk.ready : lk.editable && (!erase || lk.n > 0)
                        width: 102*form.k; height: 60*form.k; radius: Theme.r(14)*form.k
                        color: enter && enabled ? Theme.accent : hot ? Theme.mix(Theme.btn,Theme.link,.16) : Theme.btn
                        border.width: 1
                        border.color: enter && enabled ? Theme.accent : hot ? Theme.link : Theme.btnEdge.a > 0 ? Theme.btnEdge : Theme.line
                        opacity: enabled ? 1 : .52
                        scale: tap.pressed ? .92 : hot ? 1.025 : 1
                        Behavior on scale { enabled: lk.moving; NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }
                        Behavior on color { enabled: lk.moving; ColorAnimation { duration: 110 } }
                        PulseLight { visible: pad.enter && pad.enabled; hot: pad.hot }
                        Txt {
                            visible: !pad.enter && !pad.erase; anchors.centerIn: parent
                            text: pad.modelData; font.pixelSize: 23*form.k; font.weight: 600
                        }
                        Icon {
                            visible: pad.enter || pad.erase; anchors.centerIn: parent
                            name: pad.enter ? "back" : "erase"; rotation: pad.enter ? 180 : 0; size: 24*form.k
                            color: pad.enter && pad.enabled ? Theme.on : Theme.text2
                        }
                        HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { id: tap; onTapped: lk.press(pad.modelData) }
                        Accessible.role: Accessible.Button
                        Accessible.name: enter ? "Увійти" : erase ? "Стерти цифру" : modelData
                        Accessible.onPressAction: if (enabled) lk.press(modelData)
                    }
                }
            }
            Txt {
                x: 20*form.k; width: parent.width-x*2; height: 64*form.k; y: 475*form.k
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: lk.note || (lk.opening || lk.busy ? "" : "Enter — увійти     ·     Esc — очистити")
                color: lk.note ? Theme.badInk : Theme.muted
                font.pixelSize: 14*form.k; font.weight: 500
            }
        }
    }
    SequentialAnimation {
        id: shake
        NumberAnimation { target: dots; property: "anchors.horizontalCenterOffset"; to: -9; duration: 55 }
        NumberAnimation { target: dots; property: "anchors.horizontalCenterOffset"; to: 8; duration: 90 }
        NumberAnimation { target: dots; property: "anchors.horizontalCenterOffset"; to: 0; duration: 95 }
    }
}
