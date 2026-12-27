import QtQuick

// Години: «09:00 ×  18:00 ×  +». changed(list) — новий перелік
Flow {
    id: t
    property var value: []
    property string empty: "без часу"
    signal changed(var list)
    spacing: 6
    Txt { visible: !t.value.length; height: 32; text: t.empty; color: Theme.muted; font.pixelSize: 13; rightPadding: 4 }
    Repeater { model: t.value
        Rectangle { required property string modelData; width: tx.implicitWidth + 42; height: 32; radius: Theme.r(9); color: Theme.btn; border.color: Theme.btnEdge
            Txt { id: tx; x: 11; height: parent.height; text: modelData; font.pixelSize: 13; font.weight: 600 }
            Rectangle { x: parent.width - 27; y: 5; width: 22; height: 22; radius: Theme.r(7); color: xh.hovered ? Theme.a(Theme.text, .14) : "transparent"; Icon { anchors.centerIn: parent; name: "close"; size: 11; weight: 2.2; color: Theme.muted }
                HoverHandler { id: xh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: t.changed(t.value.filter(x => x !== modelData)) } } } }
    Rectangle {
        width: 82; height: 32; radius: Theme.r(9); color: Theme.field; border.width: ti.activeFocus ? 1.5 : 1; border.color: ti.activeFocus ? Theme.link : Theme.edge
        Icon { x: 9; anchors.verticalCenter: parent.verticalCenter; name: "plus"; size: 13; color: Theme.muted }
        TextInput { id: ti; x: 28; width: 50; height: parent.height; verticalAlignment: TextInput.AlignVCenter; maximumLength: 5; color: Theme.text; font.family: Theme.font; font.pixelSize: 13; selectByMouse: true; selectionColor: Theme.accent; selectedTextColor: Theme.on
            function take() { const m = /^(\d{1,2})[:. ]?(\d{2})$/.exec(text.trim()); if (!text.trim()) return; if (!m || +m[1] > 23 || +m[2] > 59) { App.toast("Час — як 09:00", "error"); return } const v = App.p2(+m[1]) + ":" + m[2]; text = ""; if (!t.value.includes(v)) t.changed(t.value.concat([v]).sort()) }
            onAccepted: take(); onActiveFocusChanged: if (!activeFocus) take() }
        Txt { visible: !ti.text && !ti.activeFocus; x: 28; height: parent.height; text: "час"; color: Theme.muted; font.pixelSize: 13 }
        HoverHandler { id: th; cursorShape: Qt.IBeamCursor } Tip { text: "Впиши час, напр. 18:30, і натисни Enter"; shown: th.hovered && !ti.activeFocus }
    }
}
