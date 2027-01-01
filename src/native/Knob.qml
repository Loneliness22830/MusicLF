import QtQuick

// Одне налаштування: назва, пояснення й відповідний елемент (перемикач, вибір, повзунок, текст…)
Item {
    id: k
    property var f: ({})
    property var host: null
    readonly property var v: host && host.vals ? host.vals[f.key] : undefined
    property bool highlighted: false
    readonly property bool odd: !!host && host.isChanged(f.key)
    readonly property int textLen: (f.options || []).reduce((a, o) => a + App.clean(o[1]).length + 4, 0)
    readonly property bool liveEdit: !!host && host.liveEdits === true
    objectName: liveEdit ? "qKnob_"+(f.key || "") : ""
    readonly property bool under: ["text", "area", "times", "days7", "genres", "templates", "multi", "order", "rubrics"].includes(f.t) || (f.t === "seg" && (textLen > 44 || liveEdit)) || (liveEdit && width < 530 && ["range","num","sel"].includes(f.t))
    function put(x) { host.set(f.key, x) }
    visible: !!host && host.shown(f)
    width: parent ? parent.width : 0; height: visible ? body.height + 22 : 0
    Rectangle {
        anchors { fill: parent; leftMargin: -8; rightMargin: -8 }
        color: k.highlighted ? Theme.a(Theme.link, .13) : "transparent"
        radius: Theme.r(7)
    }
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    Column {
        id: body
        y: 11; width: parent.width; spacing: k.under ? 8 : 0
        Item {
            width: parent.width; height: Math.max(lab.height, k.under ? 0 : 34)
            Column { id: lab; anchors.verticalCenter: parent.verticalCenter; width: parent.width - (k.under ? 40 : right.width + 50); spacing: 3
                Txt { width: parent.width; text: App.clean(k.f.label); font.weight: 500; wrapMode: Text.Wrap; elide: Text.ElideNone }
                Txt { visible: !!k.f.help; width: parent.width; text: App.clean(k.f.help || ""); font.pixelSize: 12; color: Theme.muted; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.15 } }
            Btn { visible: k.odd; anchors { right: parent.right; rightMargin: k.under ? 0 : right.width + 8; verticalCenter: parent.verticalCenter } icon: "undo"; kind: "ghost"; implicitWidth: 30; implicitHeight: 28; tip: "Повернути стандартне значення"; onClicked: k.host.reset([k.f.key]) }
            Loader { id: right; active: !k.under; anchors { right: parent.right; verticalCenter: parent.verticalCenter } sourceComponent: k.under ? null : ({sw: cSw, seg: cSeg, sel: cSel, range: cRange, scale: cRange, num: cNum, time: cTime})[k.f.t] || null }
        }
        Loader { active: k.under && k.visible; visible: active; width: parent.width; sourceComponent: !k.under ? null : ({text: cText, area: cArea, seg: cPicks, range: cRange, num: cNum, sel: cSel, times: cTimes, days7: cDays, genres: cGenres, templates: cTpl, multi: cMulti, order: cOrder, rubrics: cRub})[k.f.t] || null }
    }
    readonly property var wd: ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]

    Component { id: cSw; Sw { on: !!k.v; onToggled: x => k.put(x) } }
    Component { id: cSeg; Seg { value: k.v; items: (k.f.options || []).map(o => ({k: o[0], t: App.clean(o[1])})); onPicked: x => k.put(x) } }
    Component { id: cPicks; Flow { spacing: 7; Repeater { model: k.f.options || []; Pick { required property var modelData; text: App.clean(modelData[1]); on: k.v === modelData[0]; onClicked: k.put(modelData[0]) } } } }
    Component { id: cSel; Drop { value: k.v; items: (k.f.options || []).map(o => ({k: o[0], t: k.f.key.endsWith("_emoji") ? o[1] : App.clean(o[1])})); onPicked: x => k.put(x) } }
    Component { id: cRange; Row { spacing: 12
        Slide { id: sl; width: 190; anchors.verticalCenter: parent.verticalCenter; readonly property real st: k.f.step || 1; function real(x) { return Math.round((k.f.min + x * (k.f.max - k.f.min)) / st) * st } value: (Number(k.v) - k.f.min) / (k.f.max - k.f.min); onMoved: x => { if (k.liveEdit && real(x) !== k.v) k.put(real(x)) }; onDone: x => { const n = real(x); if (n !== k.v) k.put(n) } }
        Txt { width: 58; height: 32; horizontalAlignment: Text.AlignRight; text: (sl.held ? sl.real(sl.at) : k.v) + (k.f.unit || ""); font.weight: 600; font.pixelSize: 13 } } }
    Component { id: cNum; Row { spacing: 8
        Rectangle { width: 124; height: 34; radius: Theme.r(9); color: Theme.field; border.width: ni.activeFocus ? 1.5 : 1; border.color: ni.activeFocus ? Theme.link : Theme.edge
            readonly property real st: k.f.step || 1
            function to(n) { n = Math.max(k.f.min, Math.min(k.f.max, Math.round(n))); if (n !== k.v) k.put(n); ni.text = Qt.binding(() => String(k.v)) }
            Btn { x: 1; y: 1; width: 32; kind: "ghost"; Txt { anchors.centerIn: parent; text: "−"; font.pixelSize: Theme.px(20, 17); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; color: Theme.muted } enabled: k.v > k.f.min; onClicked: parent.to(Number(k.v) - parent.st) }
            TextInput { id: ni; anchors.centerIn: parent; width: 54; horizontalAlignment: TextInput.AlignHCenter; text: String(k.v); color: Theme.text; font.family: Theme.font; font.pixelSize: 14; font.weight: 600; validator: RegularExpressionValidator { regularExpression: /-?\d{0,6}/ } selectByMouse: true; selectionColor: Theme.accent; selectedTextColor: Theme.on
                onTextEdited: if (k.liveEdit && text !== "" && Number.isInteger(Number(text)) && Number(text) >= k.f.min && Number(text) <= k.f.max && Number(text) !== k.v) k.put(Number(text)); onEditingFinished: if (text !== "" && Number(text) !== k.v) parent.to(Number(text)); onActiveFocusChanged: if (activeFocus) selectAll(); Keys.onUpPressed: parent.to(Number(k.v) + parent.st); Keys.onDownPressed: parent.to(Number(k.v) - parent.st) }
            Btn { x: parent.width - 33; y: 1; width: 32; kind: "ghost"; Txt { anchors.centerIn: parent; text: "+"; font.pixelSize: Theme.px(20, 17); font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; color: Theme.muted } enabled: k.v < k.f.max; onClicked: parent.to(Number(k.v) + parent.st) } }
        Txt { width: Math.max(26, implicitWidth); height: 34; visible: !!k.f.unit; text: k.f.unit || ""; color: Theme.muted; font.pixelSize: 13 } } }
    Component { id: cTime; Field { width: 88; icon: "clock"; text: k.v || ""
        readonly property bool editing: input.activeFocus
        onEditingChanged: if (!editing && text !== k.v) take()
        function take() { const m = /^(\d{1,2})[:. ]?(\d{2})$/.exec(text.trim()); if (m && +m[1] < 24 && +m[2] < 60) { const t = App.p2(+m[1]) + ":" + m[2]; if (t !== k.v) k.put(t) } else App.toast("Час — як 09:00", "error"); text = Qt.binding(() => k.v || "") } onAccepted: input.focus = false } }
    // текст зберігається, коли натиснули Enter або вийшли з поля
    component Line1: Field { id: ln; property string was; signal took(string t); text: was; readonly property bool foc: input.activeFocus; onFocChanged: if (!foc) go(); onAccepted: input.focus = false; onWasChanged: if (!foc) text = was; function go() { if (text !== was) took(text) } Component.onDestruction: if (!k.liveEdit) go() }
    Component { id: cText; Line1 { was: k.v === undefined || k.v === null ? "" : String(k.v); hint: k.f.ph || ""; onEdited: t => { if (k.liveEdit) k.put(t) }; onTook: t => k.put(t) } }
    Component { id: cArea; Area { id: ar; readonly property string was: k.v || ""; least: 34 + 20 * (k.f.rows || 3); hint: k.f.ph || ""; readonly property bool foc: input.activeFocus; Component.onCompleted: text = was; onWasChanged: if (!foc) text = was; onEdited: t => { if (k.liveEdit) k.put(t) }; onFocChanged: if (!foc && text !== was) k.put(text); onSave: if (text !== was) k.put(text); Component.onDestruction: if (!k.liveEdit && text !== was) k.put(text) } }
    Component { id: cTpl; Area { readonly property string was: (k.v || []).join("\n---\n"); least: 110; hint: "Перший підпис\n---\nДругий підпис"; readonly property bool foc: input.activeFocus; function go() { if (text !== was) k.put(text.split(/\n-{3,}\n/).map(x => x.trim()).filter(x => x)) } Component.onCompleted: text = was; onWasChanged: if (!foc) text = was; onFocChanged: if (!foc) go(); onSave: go(); Component.onDestruction: go() } }
    Component { id: cTimes; Times { value: k.v || []; empty: k.f.key === "weekend_times" ? "як у будні" : "не вказано"; onChanged: l => k.put(l) } }
    Component { id: cDays; Column { spacing: 6; Repeater { model: 7; Row { required property int index; width: parent.width; spacing: 10; Txt { width: 92; height: 32; text: k.wd[index]; font.pixelSize: 13; color: Theme.text2 } Line1 { width: parent.width - 102; was: (k.v || [])[index] || ""; hint: "як загальний"; onTook: t => { const l = (k.v || ["", "", "", "", "", "", ""]).slice(); l[index] = t; k.put(l) } } } } } }
    Component { id: cGenres; Column { spacing: 6; Repeater { model: k.f.options || []; Row { required property var modelData; width: parent.width; spacing: 10; Txt { width: 152; height: 32; text: App.clean(modelData[1]); font.pixelSize: 13; color: Theme.text2 } Line1 { width: parent.width - 162; was: (k.v || {})[modelData[0]] || ""; hint: "як загальний"; onTook: t => { const o = Object.assign({}, k.v || {}); if (t.trim()) o[modelData[0]] = t; else delete o[modelData[0]]; k.put(o) } } } } } }
    Component { id: cMulti; Flow { spacing: 7; Repeater { model: k.f.options || []; Pick { required property var modelData; readonly property bool has: (k.v || []).includes(modelData[0]); text: App.clean(modelData[1]); icon: has ? "check" : ""; on: has; onClicked: k.put(has ? k.v.filter(x => x !== modelData[0]) : (k.v || []).concat([modelData[0]])) } } } }
    Component { id: cOrder; Column { id: oc; spacing: 4; Repeater { model: k.v || []; Rectangle { id: oi; required property string modelData; required property int index; width: Math.min(420, oc.width); height: 36; radius: Theme.r(9); color: Theme.field; function mv(d) { const l = k.v.slice(), j = index + d; if (j < 0 || j >= l.length) return; [l[index], l[j]] = [l[j], l[index]]; k.put(l) }
        Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: oi.modelData; size: 17; color: Theme.muted } Txt { x: 42; height: 36; text: App.clean(((k.f.options || []).find(o => o[0] === oi.modelData) || ["", oi.modelData])[1]); font.pixelSize: 13; font.weight: 500 }
        Row { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } Btn { icon: "up"; kind: "ghost"; implicitWidth: 30; implicitHeight: 28; enabled: oi.index > 0; onClicked: oi.mv(-1) } Btn { icon: "down"; kind: "ghost"; implicitWidth: 30; implicitHeight: 28; enabled: oi.index < k.v.length - 1; onClicked: oi.mv(1) } } } } } }
    Component { id: cRub; Column { spacing: 6; Txt { visible: !k.host.live.rubric_folders.length; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.muted; text: "Створи в папці music підпапку (напр. retro чи lofi) і поклади туди пісні, тоді тут з'явиться вибір" }
        Repeater { model: k.host.live.rubric_folders.length ? 7 : 0; Row { required property int index; spacing: 10; Txt { width: 92; height: 32; text: k.wd[index]; font.pixelSize: 13; color: Theme.text2 } Drop { value: (k.v || {})[index] || ""; items: [{k: "", t: "без рубрики"}].concat(k.host.live.rubric_folders.map(x => ({k: x, t: x}))); onPicked: x => { const o = Object.assign({}, k.v || {}); if (x) o[index] = x; else delete o[index]; k.put(o) } } } } } }
}
