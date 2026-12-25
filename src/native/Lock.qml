import QtQuick
import QtQuick.Shapes

// Екран блокування: нічна Земля, годинник і PIN. Нічого про канал тут не показується. Завжди темний, як «Очікування».
Rectangle {
    id: lk
    color: "#04060b"
    property int wait: 0
    property bool busy: false
    property bool opening: false
    property string err
    property date now: new Date()
    readonly property real u: Math.max(.74, Math.min(1.5, width / 1360, height / 860))
    readonly property int n: pin.text.length
    readonly property bool ready: n >= 4 && !busy && wait <= 0
    readonly property var days: ["Неділя", "Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота"]
    readonly property var months: ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]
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
    function fail(t) { err = t; shake.restart() }
    Timer { running: true; interval: 1000; repeat: true; onTriggered: { lk.now = new Date(); if (lk.wait > 0) { lk.wait--; lk.err = lk.wait > 0 ? "Забагато спроб. Зачекай " + lk.wait + " с" : "" } } }
    Timer { id: leave; interval: Theme.motion ? 420 : 1; onTriggered: root.locked = false }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true; onPressed: pin.forceActiveFocus() }

    Globe {
        id: globe
        anchors.fill: parent; scene: true; lon: 14; lat: 4
        radius: Math.max(lk.width * .6, lk.height * .84) * (lk.opening ? 1.12 : 1)
        cx: lk.width / 2; cy: lk.height * .57 + radius
        Behavior on radius { enabled: lk.opening && Theme.motion; NumberAnimation { duration: 480; easing.type: Easing.InCubic } }
    }
    // внизу трохи темніше, щоб поле читалося над вогнями міст
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: parent.height * .45
        gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Qt.rgba(4/255, 6/255, 11/255, .82) } } }

    Shape {
        anchors.fill: parent; opacity: all.opacity
        ShapePath { strokeWidth: -1
            fillGradient: RadialGradient { centerX: lk.width / 2; centerY: lk.height * .655 + 100 * lk.u; focalX: centerX; focalY: centerY; centerRadius: 270 * lk.u
                GradientStop { position: 0; color: Qt.rgba(4/255, 6/255, 11/255, .62) } GradientStop { position: .45; color: Qt.rgba(4/255, 6/255, 11/255, .4) } GradientStop { position: 1; color: "transparent" } }
            PathRectangle { width: lk.width; height: lk.height } }
    }

    Item {
        id: all
        anchors.fill: parent; opacity: 0; scale: lk.opening ? 1.04 : 1
        Component.onCompleted: { fadeIn.enabled = Theme.motion; opacity = Qt.binding(() => lk.opening ? 0 : 1) }
        Behavior on opacity { id: fadeIn; enabled: false; NumberAnimation { duration: lk.opening ? 260 : 500; easing.type: Easing.OutCubic } }
        Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 420; easing.type: Easing.InCubic } }

        // годинник
        Column {
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * .125; spacing: 4 * lk.u
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: lk.days[lk.now.getDay()] + ", " + lk.now.getDate() + " " + lk.months[lk.now.getMonth()]; color: "#c3ccde"; font.pixelSize: 21 * lk.u; font.weight: 500; elide: Text.ElideNone }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: App.p2(lk.now.getHours()) + ":" + App.p2(lk.now.getMinutes()); color: "#fff"; font.pixelSize: 132 * lk.u; font.weight: 600; font.letterSpacing: -5 * lk.u; lineHeight: .95; elide: Text.ElideNone }
        }

        // вхід
        Column {
            id: box
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * .655; spacing: 0; width: 300 * lk.u
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter; width: 64 * lk.u; height: width; radius: width / 2; color: Theme.accent
                Row { visible: !App.info.logo; anchors.centerIn: parent; spacing: 4 * lk.u
                    Repeater { model: [13, 26, 19, 9]; Rectangle { required property int modelData; width: 4.5 * lk.u; height: modelData * lk.u; radius: width / 2; color: Theme.on; anchors.verticalCenter: parent.verticalCenter } } }
                RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: width / 2; source: App.info.logo }
            }
            Txt { width: parent.width; topPadding: 11 * lk.u; bottomPadding: 16 * lk.u; horizontalAlignment: Text.AlignHCenter; text: App.info.name; color: "#fff"; font.pixelSize: 18 * lk.u; font.weight: 600 }

            Rectangle {
                id: pill
                width: parent.width; height: 54 * lk.u; radius: height / 2
                color: Qt.rgba(14/255, 21/255, 37/255, .86); border.width: 1.5
                border.color: lk.err ? "#ff7a7e" : pin.activeFocus && lk.wait <= 0 ? Theme.mix(Theme.accent, "#ffffff", .12) : Qt.rgba(130/255, 160/255, 215/255, .3)
                Behavior on border.color { ColorAnimation { duration: 160 } }
                // цифри видно лише крапками
                TextInput {
                    id: pin
                    anchors.fill: parent; opacity: 0; echoMode: TextInput.NoEcho; cursorVisible: false; activeFocusOnTab: true
                    inputMethodHints: Qt.ImhDigitsOnly | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText; validator: RegularExpressionValidator { regularExpression: /[0-9]{0,12}/ }
                    enabled: lk.wait <= 0 && !lk.opening; onEnabledChanged: if (enabled) forceActiveFocus()
                    onTextEdited: if (lk.wait <= 0) lk.err = ""
                    Keys.onReturnPressed: lk.go(); Keys.onEnterPressed: lk.go(); Keys.onEscapePressed: clear()
                    Accessible.role: Accessible.EditableText; Accessible.name: "PIN"; Accessible.passwordEdit: true
                }
                Txt { visible: !lk.n; anchors.centerIn: parent; text: lk.wait > 0 ? "Зачекай " + lk.wait + " с" : "Введи PIN"; color: "#8d96ab"; font.pixelSize: 15.5 * lk.u }
                Row { anchors.centerIn: parent
                    Repeater { model: 12
                        Item { required property int index; readonly property bool on: index < lk.n; width: on ? 19 * lk.u : 0; height: 12 * lk.u
                            Behavior on width { enabled: Theme.motion; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
                            Rectangle { anchors.centerIn: parent; width: 10.5 * lk.u; height: width; radius: width / 2; color: "#fff"; scale: parent.on ? 1 : 0; Behavior on scale { enabled: Theme.motion; NumberAnimation { duration: 170; easing.type: Easing.OutBack } } } } } }
                Rectangle {
                    anchors { right: parent.right; rightMargin: 7 * lk.u; verticalCenter: parent.verticalCenter }
                    width: 40 * lk.u; height: width; radius: width / 2; color: gh.hovered ? Qt.lighter(Theme.accent, 1.14) : Theme.accent
                    opacity: lk.ready || lk.busy || lk.opening ? 1 : 0; visible: opacity > 0
                    Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 150 } }
                    Icon { visible: !lk.busy; anchors.centerIn: parent; name: "back"; rotation: 180; size: 19 * lk.u; weight: 2.1; color: Theme.on }
                    Rectangle { visible: lk.busy; anchors.centerIn: parent; width: 8 * lk.u; height: width; radius: width / 2; color: Theme.on }
                    HoverHandler { id: gh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: lk.go() }
                    Accessible.role: Accessible.Button; Accessible.name: "Розблокувати"
                }
            }
            Txt { width: parent.width + 80; x: -40; topPadding: 12 * lk.u; horizontalAlignment: Text.AlignHCenter; text: lk.wait > 0 || !lk.err ? (lk.wait > 0 ? "Забагато неправильних спроб" : " ") : lk.err; color: "#ff9a9d"; font.pixelSize: 14 * lk.u; font.weight: 500 }
        }
    }
    SequentialAnimation { id: shake; loops: 2
        NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 9; duration: 50 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: -9; duration: 60 } NumberAnimation { target: box; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 } }
}
