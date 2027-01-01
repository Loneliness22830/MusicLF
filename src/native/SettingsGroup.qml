import QtQuick

Card {
    id: panel
    required property var host
    required property var entry
    property bool expanded: !entry.adv
    property string focusKey
    readonly property bool marked: host.customChanged(entry.id) || entry.fields.some(f => host.isChanged(f.key))
    readonly property bool needsTags: entry.id === "cover" && !host.vals.tag_auto
    readonly property var focusField: entry.fields.find(f => f.key === focusKey)
    readonly property string blocker: focusField && !host.shown(focusField) ? host.requirement(focusField) : ""
    readonly property int inset: width < 660 ? 16 : 22
    width: parent.width
    height: content.height + 16
    radius: Theme.r(14)
    edge: flash.running ? Theme.link : Theme.edge
    border.width: flash.running ? 2 : 1

    // Для прихованих полів показуємо умову й ведемо до відповідного перемикача.
    function reveal(key) {
        expanded = true
        focusKey = key || ""
        details.forceLayout()
        content.forceLayout()
        flash.restart()
        if (focusKey && !blocker) {
            for (let i = 0; i < knobs.count; ++i) {
                const knob = knobs.itemAt(i)
                if (knob.f.key === focusKey && knob.visible) return knob
            }
        }
        return panel
    }
    Timer { id: flash; interval: 1900 }

    Column {
        id: content
        x: 8; y: 8
        width: parent.width - 16
        SettingsLink {
            id: header
            label: panel.entry.title
            width: parent.width
            height: 43
            onFollow: { header.forceActiveFocus(); panel.expanded = !panel.expanded }
            Accessible.expanded: panel.expanded
            Txt {
                id: caption
                x: panel.inset - 8
                width: Math.min(implicitWidth, parent.width - 90)
                height: parent.height
                text: header.label
                font.family: Theme.head
                font.weight: Theme.hw
                font.capitalization: Theme.hcaps
                font.wordSpacing: Theme.ws
                font.pixelSize: Theme.px(25, 17)
            }
            Rectangle {
                visible: panel.marked
                x: caption.x + caption.width + 10
                anchors.verticalCenter: parent.verticalCenter
                width: 6; height: 6; radius: 3; color: Theme.link
            }
            Icon {
                anchors { right: parent.right; rightMargin: panel.inset - 6; verticalCenter: parent.verticalCenter }
                name: panel.expanded ? "up" : "down"
                size: 16
                color: Theme.muted
            }
        }
        Column {
            id: details
            visible: panel.expanded
            x: panel.inset - 8
            width: parent.width - x * 2
            bottomPadding: 5
            Txt {
                visible: !!text
                width: parent.width
                bottomPadding: 10
                text: panel.entry.hint
                font.pixelSize: 13
                color: Theme.muted
                lineHeight: 1.2
                wrapMode: Text.Wrap
                elide: Text.ElideNone
            }
            SettingsLink {
                id: prerequisite
                visible: !!panel.blocker || panel.needsTags
                width: parent.width
                height: reason.height + 20
                label: panel.needsTags ? "Щоб вибрати обкладинку, увімкни автоматичну обробку в «Піснях»."
                      : panel.blocker ? "Щоб побачити «" + App.clean(panel.focusField.label) + "», " + panel.host.requirementText(panel.blocker) : ""
                onFollow: panel.host.jumpToKey(panel.needsTags ? "tag_auto" : panel.blocker)
                Icon { x: 4; anchors.verticalCenter: parent.verticalCenter; name: "info"; color: Theme.link }
                Txt { id: reason; x: 32; y: 10; width: parent.width - 60; text: prerequisite.label; color: Theme.link; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13 }
                Icon { anchors { right: parent.right; verticalCenter: parent.verticalCenter } name: "right"; color: Theme.link; size: 14 }
            }
            Repeater {
                id: knobs
                model: panel.entry.fields
                Knob {
                    required property var modelData
                    f: modelData
                    host: panel.host
                    highlighted: flash.running && panel.focusKey === f.key
                }
            }
            Loader {
                width: parent.width
                active: !!panel.entry.custom && !!panel.host.live
                visible: active
                sourceComponent: Extra { host: panel.host; kind: panel.entry.custom || "" }
            }
        }
    }
}
