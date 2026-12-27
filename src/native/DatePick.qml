import QtQuick

// Вибір дати (календар) і часу. value — "2026-12-25T09:00" або "" (без часу). picked(v) — коли людина змінила.
Row {
    id: d
    property string value
    property bool open: false
    property bool onlyDay: false      // лише дата, без часу
    property bool anyDay: false       // можна й минулі дні
    signal picked(string v)
    readonly property string day: value.slice(0, 10)
    readonly property string time: value.slice(11, 16)
    property int y0: 2026
    property int m0: 0
    readonly property var months: ["Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень", "Липень", "Серпень", "Вересень", "Жовтень", "Листопад", "Грудень"]
    spacing: 8
    function iso(t) { return t.getFullYear() + "-" + App.p2(t.getMonth() + 1) + "-" + App.p2(t.getDate()) }
    function show() { const t = day ? new Date(day + "T00:00") : new Date(); y0 = t.getFullYear(); m0 = t.getMonth(); const p = db.mapToItem(null, 0, 0); pop.x = Math.min(p.x, root.width - pop.width - 12); pop.y = p.y > pop.height + 16 ? p.y - pop.height - 8 : p.y + db.height + 8; open = !open }
    function setTime(text) {
        const m = /^(\d{1,2})[:. ]?(\d{2})$/.exec(text.trim())
        if (!m || +m[1] > 23 || +m[2] > 59) { App.toast("Час — як 09:00", "error"); tf.text = Qt.binding(() => d.time); return }
        const t = App.p2(+m[1]) + ":" + m[2]; tf.text = Qt.binding(() => d.time)
        if (t !== time) picked((day || iso(new Date())) + "T" + t)
    }
    function step(min) { const t = new Date((value || iso(new Date()) + "T12:00")); t.setMinutes(Math.round(t.getMinutes() / 5) * 5 + min); picked(iso(t) + "T" + App.p2(t.getHours()) + ":" + App.p2(t.getMinutes())) }

    Rectangle {
        id: db
        width: 148; height: 34; radius: Theme.r(9); color: dh.hovered ? Theme.mix(Theme.field, Theme.text, .07) : Theme.field; border.color: d.open ? Theme.link : Theme.edge
        Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: "calendar"; size: 16; color: Theme.muted }
        Txt { x: 36; height: parent.height; text: d.day ? d.day.slice(8) + "." + d.day.slice(5, 7) + "." + d.day.slice(0, 4) : "обрати день"; color: d.day ? Theme.text : Theme.muted; font.pixelSize: 13 }
        HoverHandler { id: dh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: d.show() }

    }
    Rectangle {
        visible: !d.onlyDay; width: 104; height: 34; radius: Theme.r(9); color: Theme.field; border.color: tf.activeFocus ? Theme.link : Theme.edge
        Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: "clock"; size: 16; color: Theme.muted }
        TextInput { id: tf; x: 36; width: 60; height: parent.height; verticalAlignment: TextInput.AlignVCenter; text: d.time; color: Theme.text; font.family: Theme.font; font.pixelSize: 13; selectByMouse: true; selectionColor: Theme.accent; selectedTextColor: Theme.on; maximumLength: 5
            onActiveFocusChanged: if (activeFocus) selectAll(); else if (text !== d.time) d.setTime(text)
            onAccepted: focus = false; Keys.onUpPressed: d.step(5); Keys.onDownPressed: d.step(-5) }
        Txt { visible: !tf.text && !tf.activeFocus; x: 36; height: parent.height; text: "час"; color: Theme.muted; font.pixelSize: 13 }
        WheelHandler { onWheel: e => d.step(e.angleDelta.y > 0 ? 5 : -5) }
    }
    // календар — поверх усього вікна: клік повз нього закриває
    Item {
        id: layer
        parent: root.contentItem; anchors.fill: parent; z: 50; visible: d.open
        MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: d.open = false; onWheel: d.open = false }
        Rectangle {
            id: pop
            width: 268; height: 292; radius: Theme.r(13); color: Theme.pop; border.color: Theme.line2
            MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = true }
            Btn { x: 8; y: 8; icon: "left"; kind: "ghost"; onClicked: { if (--d.m0 < 0) { d.m0 = 11; d.y0-- } } }
            Txt { x: 46; width: parent.width - 92; y: 8; height: 32; horizontalAlignment: Text.AlignHCenter; text: d.months[d.m0] + " " + d.y0; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(19, 15) }
            Btn { x: parent.width - width - 8; y: 8; icon: "right"; kind: "ghost"; onClicked: { if (++d.m0 > 11) { d.m0 = 0; d.y0++ } } }
            Row { x: 8; y: 44; Repeater { model: ["пн", "вт", "ср", "чт", "пт", "сб", "нд"]; Txt { required property string modelData; width: 36; horizontalAlignment: Text.AlignHCenter; text: modelData; color: Theme.muted; font.pixelSize: 12 } } }
            Grid {
                x: 8; y: 66; columns: 7
                Repeater {
                    model: 42
                    Rectangle {
                        required property int index
                        readonly property date at: new Date(d.y0, d.m0, 1 - (new Date(d.y0, d.m0, 1).getDay() + 6) % 7 + index)
                        readonly property string key: d.iso(at)
                        readonly property bool past: !d.anyDay && key < d.iso(new Date())
                        width: 36; height: 36; radius: Theme.r(10)
                        color: key === d.day ? Theme.accent : ch.hovered && !past ? Theme.fill : "transparent"
                        border.width: key === d.iso(new Date()) && key !== d.day ? 1 : 0; border.color: Theme.accent
                        Txt { anchors.centerIn: parent; text: at.getDate(); font.pixelSize: 13; opacity: at.getMonth() !== d.m0 || past ? .35 : 1; color: key === d.day ? Theme.on : Theme.text }
                        HoverHandler { id: ch; enabled: !parent.past; cursorShape: Qt.PointingHandCursor }
                        TapHandler { enabled: !parent.past; onTapped: { d.open = false; d.picked(d.onlyDay ? key : key + "T" + (d.time || App.info.times[0] || "12:00")) } }
                    }
                }
            }
        }
    }
}
