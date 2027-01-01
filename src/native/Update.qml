import QtQuick

// «Є нова версія»: що змінилось і чи ставити. Без «Оновити» нічого не завантажується.
Rectangle {
    id: w
    property var s: null                     // стан від online.py
    readonly property string stage: s ? s.stage : ""
    readonly property bool going: ["load", "wait", "test", "ready", "done"].includes(stage)
    signal gone()
    function take(r) { if (r.cur !== undefined) s = r; if (!s.new && !s.stage) gone() }
    function call(op) { App.call("up", {op: op}, take) }
    function close() { if (going) return; App.call("up", {op: stage === "error" ? "clear" : "later"}); gone() }
    color: Qt.rgba(0, 0, 0, .55); opacity: 0; focus: true
    Keys.onEscapePressed: close()
    Component.onCompleted: { opacity = 1; call("state") }
    Behavior on opacity { NumberAnimation { duration: Theme.motion ? 180 : 0 } }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true }
    Timer { interval: 350; repeat: true; running: w.going; onTriggered: w.call("state") }

    Item {
        visible: !!w.s; anchors.centerIn: parent; width: Math.min(580, parent.width - 60); height: col.height + 52
        scale: Theme.motion ? .975 + .025*w.opacity : 1
        Card { anchors.fill: parent; radius: Theme.r(18); from: Theme.pop }
        Column { id: col; x: 28; y: 26; width: parent.width - 56; spacing: 18
            Row { spacing: 15
                Rectangle { width: 46; height: 46; radius: Theme.r(13); color: Theme.accent; clip: true; Image { anchors.fill: parent; source: backend.iconUrl; sourceSize { width: 92; height: 92 } } }
                Column { width: col.width - 61; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                    Txt { text: w.stage === "ready" || w.stage === "done" ? "Нову версію встановлено" : w.going ? "Оновлення програми" : "Є нова версія"; font.pixelSize: Theme.px(26, 22); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws}
                    Txt { width: parent.width; visible: !!w.s && !!w.s.new; text: visible ? w.s.new.version + " · " + w.s.new.mb + " МБ · у тебе " + w.s.cur : ""; font.pixelSize: 13; color: Theme.muted } } }

            // що змінилось
            Item { visible: !w.going && w.stage !== "error" && !!w.s && !!w.s.new; width: parent.width; height: Math.min(list.height, Math.max(120, w.height - 330))
                Flickable { id: fl; anchors.fill: parent; contentHeight: list.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                    Column { id: list; width: fl.width - 14; spacing: 12
                        Repeater { model: w.s && w.s.new ? w.s.new.items : []
                            Row { required property string modelData; width: list.width; spacing: 13
                                Rectangle { y: 7; width: 6; height: 6; radius: Theme.r(3); color: Theme.accent }
                                Txt { width: parent.width - 19; text: modelData; textFormat: Text.PlainText; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25; color: Theme.text2 } } } } }
                Bar { view: fl } }

            // хід оновлення
            Column { visible: w.going; width: parent.width; spacing: 14
                Row { spacing: 12
                    Spin { visible: w.stage !== "load" && w.stage !== "done"; scale: .8; anchors.verticalCenter: parent.verticalCenter }
                    Icon { visible: w.stage === "done"; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 20; weight: 2.4; color: Theme.goodInk }
                    Txt { width: col.width - (w.stage === "load" ? 0 : 40); anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25; font.weight: 500
                          text: ({load: "Завантажую… " + (w.s ? w.s.pct : 0) + " %", wait: "Чекаю, поки програма закінчить публікацію чи обробку відео", test: "Ставлю й перевіряю, чи нова версія запускається",
                                  ready: "Перезапущуся, щойно програма закінчить публікацію чи обробку відео", done: "Готово, перезапускаюся"})[w.stage] || "" } }
                Rectangle { visible: w.stage === "load"; width: parent.width; height: 6; radius: Theme.r(3); color: Theme.fill
                    Rectangle { width: Math.max(6, parent.width * (w.s ? w.s.pct : 0) / 100); height: 6; radius: Theme.r(3); color: Theme.meter; Behavior on width { NumberAnimation { duration: Theme.motion ? 250 : 0 } } } } }

            Row { visible: w.stage === "error"; spacing: 11; Icon { y: 1; name: "alert"; size: 18; color: Theme.badInk } Txt { width: col.width - 29; text: w.s ? w.s.why : ""; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25 } }

            Txt { visible: !w.going && w.stage !== "error"; width: parent.width; text: "Програма завантажить файли, перевірить їх і перезапуститься. Черга, пісні й налаштування не зміняться."; font.pixelSize: 13; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.25 }

            Row { visible: w.stage !== "done" && w.stage !== "test"; spacing: 9
                Btn { visible: !w.going && !(w.s && w.s.setup); kind: "acc"; implicitHeight: 38; pad: 20; text: w.stage === "error" ? "Спробувати ще раз" : "Оновити"; onClicked: w.call("start") }
                Btn { visible: !w.going && !!w.s && w.s.setup; kind: "acc"; implicitHeight: 38; pad: 20; icon: "out"; text: "Відкрити сторінку інсталятора"; onClicked: { backend.web(w.s.page); w.close() } }
                Btn { visible: !w.going; implicitHeight: 38; pad: 18; text: w.stage === "error" ? "Закрити" : "Пізніше"; onClicked: w.close() }
                Btn { visible: w.stage === "load" || w.stage === "wait"; implicitHeight: 38; pad: 18; text: "Скасувати"; onClicked: w.call("stop") }
                Btn { visible: w.stage === "ready"; implicitHeight: 38; pad: 18; text: "Сховати"; onClicked: w.gone() } }
        }
    }
}
