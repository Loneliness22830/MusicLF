import QtQuick

// Випадний список: items — [{k, t, icon, sub, bad}], value — обране. Меню малюється поверх усього вікна.
Rectangle {
    id: d
    property var items: []
    property var value
    property string text          // напис замість обраного (для меню дій)
    property string icon
    property string tip
    property bool open: false
    onVisibleChanged: if (!visible) open = false
    property bool plain: false     // лише значок, без стрілки й тла
    property real menuWidth: 0
    signal picked(var k)
    readonly property var cur: items.find(x => x.k === value) || null
    width: plain ? 32 : Math.min(260, lab.implicitWidth + (icon ? 24 : 0) + 42); height: 32; radius: Theme.r(9)
    color: plain ? (dh.hovered || open ? Theme.fill : "transparent") : dh.hovered || open ? (Theme.invert ? Theme.fill : Theme.mix(Theme.btn, Theme.text, .1)) : Theme.btn
    border.width: plain ? 0 : activeFocus ? 2 : 1; border.color: activeFocus ? Theme.link : Theme.edge; activeFocusOnTab: true
    Keys.onSpacePressed: show(); Keys.onReturnPressed: show(); Keys.onEscapePressed: open = false
    // Закриття прибирає делегати списку. Завершуємо вибір у контексті самого поля.
    function choose(key) { open = false; picked(key) }
    function show() {
        const p = mapToItem(null, 0, 0), h = Math.min(items.length * 34 + 12, 380)
        pop.height = h; pop.x = Math.max(8, Math.min(p.x, root.width - pop.width - 10)); pop.y = p.y + height + h + 14 > root.height && p.y > h + 14 ? p.y - h - 6 : p.y + height + 6
        open = !open
        if (open) menuMotion.play(0, pop.y > p.y ? -5 : 5)
    }
    Loader {anchors.fill:parent;active:Theme.clay && d.visible && !d.plain;sourceComponent:Relief {tint:d.color;round:d.radius;stroke:d.border.color;inset:d.open;depth:2;focused:d.activeFocus}}
    Icon { visible: !!d.icon; x: d.plain ? 7 : 12; anchors.verticalCenter: parent.verticalCenter; name: d.icon; size: d.plain ? 18 : 15; color: d.plain && !dh.hovered ? Theme.muted : Theme.text2 }
    Txt { id: lab; visible: !d.plain; x: d.icon ? 35 : 12; height: parent.height; width: parent.width - x - 28; text: d.text || (d.cur ? d.cur.t : "—"); font.family: Theme.label; font.weight: Theme.lw; font.pixelSize: Theme.px(14, 13); font.letterSpacing: Theme.ls; font.capitalization: Theme.lcaps; font.wordSpacing: Theme.ws }
    Icon { visible: !d.plain; anchors { right: parent.right; rightMargin: 11; verticalCenter: parent.verticalCenter } name: "chevron"; size: 11; color: Theme.muted; weight: 2.2
        rotation: d.open ? 180 : 0
        Behavior on rotation { enabled: Theme.motion; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    }
    HoverHandler { id: dh }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: d.show() }
    Tip { text: d.tip; shown: dh.hovered && !d.open }
    Item {
        parent: root.contentItem; anchors.fill: parent; z: 50; visible: d.open
        MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.RightButton; onClicked: d.open = false; onWheel: d.open = false }
        Rectangle {
            id: pop
            transform: menuMotion.offset
            Reveal { id: menuMotion; panel: pop; ms: 130 }
            width: Math.max(d.menuWidth, d.width, 190); radius: Theme.r(12); color: Theme.pop; border.color: Theme.line2
            Loader {anchors.fill:parent;active:Theme.clay && d.open;sourceComponent:Relief {tint:pop.color;round:pop.radius;stroke:pop.border.color;depth:4}}
            MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: e => e.accepted = false }
            ListView {
                id: lv
                anchors { fill: parent; margins: 6 } clip: true; model: d.open ? d.items : []; boundsBehavior: Flickable.StopAtBounds
                delegate: Rectangle {
                    required property var modelData
                    width: lv.width; height: 34; radius: Theme.r(8); color: ih.hovered ? Theme.a(modelData.bad ? Theme.bad : Theme.text, .1) : "transparent"
                    Icon { visible: !!modelData.icon; x: 10; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon || ""; size: 16; color: modelData.bad ? Theme.bad : Theme.muted }
                    Txt { x: modelData.icon ? 36 : 11; height: parent.height; width: parent.width - x - 30 - (sb.visible ? sb.implicitWidth : 0); text: modelData.t; font.pixelSize: 13; font.weight: modelData.k === d.value ? 600 : 500; color: modelData.bad ? Theme.bad : Theme.text }
                    Txt { id: sb; visible: !!modelData.sub; anchors { right: parent.right; rightMargin: 12 } height: parent.height; text: modelData.sub || ""; font.pixelSize: 12; color: Theme.muted }
                    Icon { visible: d.value !== undefined && modelData.k === d.value; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } name: "check"; size: 15; color: Theme.link; weight: 2.2 }
                    HoverHandler { id: ih; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: d.choose(modelData.k) }
                }
            }
            Bar { view: lv }
        }
    }
}
