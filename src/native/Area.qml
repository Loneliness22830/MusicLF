import QtQuick

// Багаторядкове поле вводу з прокруткою
Rectangle {
    id: a
    property alias text: ed.text
    property alias input: ed
    property string hint
    property real least: 92
    property real most: 230
    signal edited(string text)
    signal save()
    signal key(var e)                 // інші сполучення з Ctrl
    function wrap(m) {                // виділене — у розмітку (або назад)
        let s = ed.selectionStart, e = ed.selectionEnd; const v = ed.text
        while (s < e && /\s/.test(v[s])) s++; while (e > s && /\s/.test(v[e - 1])) e--
        if (s === e) { App.toast("Спершу виділи слово чи фразу в тексті", ""); return }
        const n = m.length
        if (v.slice(s - n, s) === m && v.slice(e, e + n) === m) { ed.remove(e, e + n); ed.remove(s - n, s); s -= n; e -= n } else { ed.insert(e, m); ed.insert(s, m); s += n; e += n }
        ed.forceActiveFocus(); ed.select(s, e); edited(ed.text)
    }
    function quote() {
        const v = ed.text; let s = v.lastIndexOf("\n", ed.selectionStart - 1) + 1, e = v.indexOf("\n", ed.selectionEnd); if (e < 0) e = v.length
        const l = v.slice(s, e).split("\n"), all = l.every(x => x.startsWith("> ")), t = l.map(x => all ? x.slice(2) : "> " + x).join("\n")
        ed.remove(s, e); ed.insert(s, t); ed.forceActiveFocus(); ed.select(s, s + t.length); edited(ed.text)
    }
    function insert(t) { const k = ed.cursorPosition, before = ed.text.slice(0, k); ed.insert(k, (before && !/\s$/.test(before) ? " " : "") + t); ed.forceActiveFocus(); edited(ed.text) }
    width: parent ? parent.width : 0; height: Math.max(least, Math.min(most, ed.contentHeight + 22)); radius: Theme.r(10)
    Behavior on border.color { enabled: Theme.motion; ColorAnimation { duration: 125 } }
    color: Theme.field; border.width: ed.activeFocus ? 1.5 : 1; border.color: ed.activeFocus ? Theme.accent : Theme.line
    Loader {anchors.fill:parent;active:Theme.clay && a.visible;sourceComponent:Relief {tint:a.color;round:a.radius;stroke:a.border.color;inset:true;focused:ed.activeFocus}}
    Flickable {
        id: f
        anchors { fill: parent; margins: 11 } contentHeight: ed.contentHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        TextEdit {
            id: ed
            width: f.width; height: Math.max(f.height, contentHeight); wrapMode: TextEdit.Wrap; selectByMouse: true
            color: Theme.text; font.family: Theme.font; font.pixelSize: 14; selectionColor: Theme.accent; selectedTextColor: Theme.on
            onTextChanged: if (activeFocus) a.edited(text)
            onCursorRectangleChanged: { const c = cursorRectangle; if (c.y < f.contentY) f.contentY = c.y; else if (c.y + c.height > f.contentY + f.height) f.contentY = c.y + c.height - f.height }
            Keys.onPressed: e => { if (e.key === Qt.Key_S && e.modifiers & Qt.ControlModifier) { a.save(); e.accepted = true } else if (e.modifiers & Qt.ControlModifier) a.key(e) }
        }
    }
    Txt { visible: !ed.text && !ed.preeditText; x: 12; y: 11; width: parent.width - 24; text: a.hint; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
    HoverHandler { cursorShape: Qt.IBeamCursor }
}
