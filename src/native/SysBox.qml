import QtQuick

// Стан програми: що працює, пауза на сьогодні, останні події. Стоїть у меню ліворуч або випадає з меню вгорі.
Column {
    id: b
    property var st: ({})
    property color ink: Theme.railInk
    property color dim: Theme.railDim
    property color hair: Theme.railHair
    signal changed(var r)
    spacing: 9
    Btn { width: parent.width; visible: !!App.info.upd; icon: "refresh"; text: "Є нова версія"; kind: "acc"; onClicked: App.askUpdate() }
    Txt { text: Theme.lcaps === Font.AllUppercase ? "СИСТЕМА" : "Система"; font.pixelSize: 11; font.family: Theme.label; font.weight: Theme.lw; font.letterSpacing: Theme.ls; color: b.dim; leftPadding: 8 }
    Rectangle {
        width: parent.width; height: rows.height + 8; radius: Theme.r(11); color: "transparent"; border.color: b.hair
        Column {
            id: rows
            x: 12; y: 4; width: parent.width - 24
            Repeater {
                model: b.st.rows || []
                Item {
                    required property var modelData
                    required property int index
                    width: rows.width; height: 32
                    Rectangle { visible: index > 0; width: parent.width; height: 1; color: b.hair }
                    Txt {width:Math.max(0,parent.width-(Theme.clay?66:90));height:parent.height;text:modelData[0];font.pixelSize:13;color:b.dim}
                    Txt { anchors.right: parent.right; height: parent.height; width:Math.min(implicitWidth,Math.max(0,parent.width-(Theme.clay?66:90))); text: modelData[1]; font.pixelSize: 13
                          color: modelData[2] === "good" ? b.tone(Theme.good, Theme.goodInk) : modelData[2] === "warn" ? b.tone(Theme.warn, Theme.warnInk) : modelData[2] === "bad" ? b.tone(Theme.bad, Theme.badInk) : b.ink }
                }
            }
        }
    }
    function tone(bright, dark) { return Theme.clay ? (bright === Theme.good ? "#a6e3c5" : bright === Theme.warn ? "#ffdda5" : "#ffb2b7") : Theme.ink(ink) === "#ffffff" ? dark : bright }      // на світлому меню яскраві кольори не читаються
    Btn { width: parent.width; visible: b.st.paused !== undefined; icon: b.st.paused ? "" : "moon"; text: b.st.paused ? "Увімкнути публікацію" : "Пауза на сьогодні"; kind: b.st.paused ? "acc" : "solid"
          tip: b.st.paused ? "" : "Сьогодні з черги більше нічого не вийде, завтра публікація ввімкнеться сама"
          onClicked: App.call("app", {op: b.st.paused ? "resume" : "pause_today"}, r => { if (r.ok) b.changed(r) }) }
    Repeater {
        model: (b.st.events || []).slice(0, 4)
        Row {
            required property var modelData
            x: 8; spacing: 8
            Txt { text: modelData[0]; font.pixelSize: 12; color: b.dim }
            Txt { text: modelData[2]; width: b.width - 56; font.pixelSize: 12; color: modelData[1] === "bad" ? b.tone(Theme.bad, Theme.badInk) : modelData[1] === "warn" ? b.tone(Theme.warn, Theme.warnInk) : b.dim; wrapMode: Text.Wrap; maximumLineCount: 2 }
        }
    }
}
