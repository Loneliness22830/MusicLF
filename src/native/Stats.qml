import QtQuick

// Статистика каналу — друга половина «Історії». host — сама сторінка (дані в host.ov)
Item {
    id: t
    property var host: null
    readonly property var o: host ? host.ov : null
    property int mi: 0
    property string span: "7"
    property int days: App.pref("h_clean", 180)
    property var old: null
    property bool logs: false
    readonly property var mon: o ? o.months[mi] : null
    readonly property int cols: width > 1080 ? 3 : width > 700 ? 2 : 1
    readonly property real cw: (width - 68 - (cols - 1) * 14) / cols
    function go(id) { host.view = "posts"; host.flt = "all"; host.choose(id) }

    component Bars: Column { id: bs; property var rows: []; property bool link: false       // [назва, число, підпис, id]
        readonly property real most: Math.max(1, ...rows.map(r => r[1] || 0))
        width: parent ? parent.width : 0; spacing: 8
        Repeater { model: bs.rows; Item { required property var modelData; width: bs.width; height: 32
            Txt { width: parent.width - v.implicitWidth - 12; text: modelData[0]; font.pixelSize: 13; color: bh.hovered && bs.link ? Theme.link : Theme.text2 } Txt { id: v; anchors.right: parent.right; text: modelData[2] || App.num(modelData[1]); font.pixelSize: 13; font.weight: 600 }
            Rectangle { y: 24; width: parent.width; height: 5; radius: Theme.r(3); color: Theme.a(Theme.text, .08); Rectangle { height: 5; radius: Theme.r(3); color: Theme.meter; width: parent.width * (modelData[1] || 0) / bs.most } }
            HoverHandler { id: bh; enabled: bs.link; cursorShape: Qt.PointingHandCursor } TapHandler { enabled: bs.link; onTapped: t.go(modelData[3]) } } } }

    Flickable {
        id: fl
        visible: !!t.o; anchors { fill: parent; topMargin: 100 } contentHeight: Math.max(c1.height, last.y + last.height) + 34; clip: true; boundsBehavior: Flickable.StopAtBounds
        Column { id: c1; x: 34; y: 8; width: t.cw; spacing: 14
            Panel { title: t.mon ? t.mon.title : ""
                head: [Btn { icon: "left"; kind: "ghost"; enabled: !!t.o && t.mi < t.o.months.length - 1; onClicked: t.mi++ }, Btn { icon: "right"; kind: "ghost"; enabled: t.mi > 0; onClicked: t.mi-- }, Btn { icon: "image"; kind: "ghost"; tip: "Підсумок місяця картинкою, збережеться в папці програми"; onClicked: App.call("hs", {op: "month_png", y: t.mon.y, m: t.mon.m}) }]
                Grid { id: cal; width: parent.width; columns: 7; spacing: 4; readonly property real w: (width - 24) / 7; readonly property int peak: t.mon ? Math.max(1, ...Object.keys(t.mon.per).map(k => t.mon.per[k])) : 1
                    Repeater { model: ["пн", "вт", "ср", "чт", "пт", "сб", "нд"]; Txt { required property string modelData; width: cal.w; height: 18; horizontalAlignment: Text.AlignHCenter; text: modelData; font.pixelSize: 11; color: Theme.muted } }
                    Repeater { model: t.mon ? t.mon.first : 0; Item { width: cal.w; height: cal.w * .82 } }
                    Repeater { model: t.mon ? t.mon.days : 0; Rectangle { required property int index; readonly property int n: t.mon.per[index + 1] || 0; readonly property bool today: { const d = new Date(); return d.getDate() === index + 1 && d.getMonth() + 1 === t.mon.m && d.getFullYear() === t.mon.y }
                        width: cal.w; height: cal.w * .82; radius: Theme.r(8); color: n ? Theme.a(Theme.accent, .2 + .65 * n / cal.peak) : Theme.a(Theme.text, .045); border.width: today ? 1.5 : 0; border.color: Theme.text
                        Txt { x: 6; y: 3; text: index + 1; font.pixelSize: 11; color: n ? "#fff" : Theme.muted } Txt { visible: n > 0; anchors { right: parent.right; bottom: parent.bottom; rightMargin: 6; bottomMargin: 3 } text: n; font.pixelSize: 13; font.weight: 700; color: "#fff" } } } }
                Txt { text: t.mon ? "Постів за місяць: " + Object.keys(t.mon.per).reduce((a, k) => a + t.mon.per[k], 0) : ""; font.pixelSize: 13; color: Theme.muted } }
            Panel { title: "Коли найкраще заходить"; note: t.o && t.o.viewed ? "за " + t.o.viewed + " пост." : ""
                Bars { visible: !!t.o && t.o.best_hours.length > 0; rows: t.o ? t.o.best_hours.map(x => [App.p2(x[0]) + ":00, постів " + x[2], x[1], "≈ " + App.num(x[1])]) : [] }
                Txt { visible: !!t.o && !t.o.best_hours.length; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; text: "Замало даних: потрібні перегляди хоча б кількох постів"; color: Theme.muted; font.pixelSize: 13 } }
            Panel { visible: !!t.o && !!t.o.ab; title: "Який підпис кращий"; Txt { width: parent.width; text: t.o ? t.o.ab : ""; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.text2 } }
        }
        Column { id: mid; x: t.cols > 1 ? 34 + t.cw + 14 : 34; y: t.cols > 1 ? 8 : c1.height + 22; width: t.cw; spacing: 14
        Panel { title: "Найпопулярніше"; head: [Seg { cell: 26; value: t.span; items: [{k: "7", t: "Тиждень"}, {k: "30", t: "Місяць"}]; onPicked: k => t.span = k }]
            Bars { link: true; rows: (t.o ? (t.span === "7" ? t.o.top : t.o.top30) : []).map(x => [App.clean(x[2]) + " · " + x[1], x[3], App.num(x[3]), x[0]]) }
            Txt { visible: !!t.o && !(t.span === "7" ? t.o.top : t.o.top30).length; text: "За цей час переглядів ще немає"; color: Theme.muted; font.pixelSize: 13 } }
        Panel { visible: !!t.o && t.o.artists.length > 0; title: "Виконавці"; note: "постів і перегляди"; Bars { rows: t.o ? t.o.artists.map(x => [x[0], x[1], x[1] + (x[2] ? " · ≈ " + App.num(x[2]) : "")]) : [] } }
    }
        Column { id: last; x: t.cols > 2 ? 34 + 2 * (t.cw + 14) : mid.x; y: t.cols > 2 ? 8 : mid.y + mid.height + 14; width: t.cw; spacing: 14
        Panel { visible: !!t.o && t.o.subs.length > 1; title: "Підписники"; note: t.o && t.o.subs.length ? App.num(t.o.subs[t.o.subs.length - 1][1]) : ""; Item { width: 1; height: 8 }
            Line { pts: t.o ? t.o.subs.map(x => x[1]) : []; tips: t.o ? t.o.subs.map(x => x[0].slice(8) + "." + x[0].slice(5, 7) + " · " + App.num(x[1])) : [] } }
        Panel { title: "Тижні"; note: "постів і середні перегляди"
            Row { id: wk; width: parent.width; height: 120; spacing: 6; readonly property var l: t.o ? t.o.weeks : []; readonly property real most: Math.max(1, ...l.map(x => x[1]))
                Repeater { model: wk.l; Item { required property var modelData; width: (wk.width - 6 * (wk.l.length - 1)) / Math.max(1, wk.l.length); height: 120
                    Rectangle { id: wb; anchors { bottom: parent.bottom; bottomMargin: 18 } width: parent.width; height: Math.max(3, 82 * modelData[1] / wk.most); radius: Theme.r(5); color: wh.hovered ? Theme.link : Theme.accent } Txt { anchors { bottom: wb.top; bottomMargin: 2; horizontalCenter: parent.horizontalCenter } text: modelData[1] || ""; font.pixelSize: 11; font.weight: 600 }
                    Txt { anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } text: modelData[0].slice(0, 5); font.pixelSize: 10; color: Theme.muted; elide: Text.ElideNone; visible: parent.width > 27 } HoverHandler { id: wh } Tip { shown: wh.hovered; text: "Тиждень від " + modelData[0] + ": постів " + modelData[1] + (modelData[2] ? ", у середньому " + App.num(modelData[2]) + " переглядів" : "") } } } } }
        Panel { title: "Архів"; note: t.o ? "постів " + App.num(t.o.archive.n) + ", " + t.o.archive.size : ""
            Txt { width: parent.width; text: "Старі пости можна прибрати з диска. У каналі вони лишаться."; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; color: Theme.muted }
            Row { spacing: 8; Drop { value: t.days; items: [{k: 90, t: "старші за 3 місяці"}, {k: 180, t: "старші за пів року"}, {k: 365, t: "старші за рік"}]; onPicked: k => { t.days = k; App.setPref("h_clean", k); t.old = null } } Btn { visible: !t.old; text: "Порахувати"; onClicked: App.call("hs", {op: "cleanup", days: t.days}, r => { if (r.count !== undefined) t.old = r }) } }
            Txt { visible: !!t.old; width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 13; text: !t.old ? "" : t.old.count ? "Постів: " + t.old.count + ", звільниться " + t.old.size + ". Відновити їх уже не вийде." : "Таких старих постів немає" }
            Row { visible: !!t.old; spacing: 8; Btn { visible: !!t.old && t.old.count > 0; kind: "redfill"; text: "Видалити назавжди"; onClicked: { t.old = null; App.call("hs", {op: "cleanup", days: t.days, go: true}, r => { if (r.items) t.host.take(r); t.host.loadOv() }) } } Btn { kind: "ghost"; text: "Не треба"; onClicked: t.old = null } } }
        Panel { title: "Журнал програми"; head: [Btn { text: t.logs ? "Сховати" : "Показати"; kind: "ghost"; onClicked: t.logs = !t.logs }]
            Rectangle { visible: t.logs; width: parent.width; height: 260; radius: Theme.r(10); color: Theme.field; Flickable { id: lf; anchors { fill: parent; margins: 10 } contentHeight: lt.height; contentWidth: width; clip: true; boundsBehavior: Flickable.StopAtBounds; onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
                TextEdit { id: lt; width: lf.width; readOnly: true; selectByMouse: true; wrapMode: TextEdit.WrapAnywhere; text: t.o ? (Array.isArray(t.o.log) ? t.o.log.join("\n") : t.o.log) : ""; color: Theme.text2; font.family: "Consolas"; font.pixelSize: 11 } } Bar { view: lf } } }
        }
    }
    Bar { view: fl; visible: fl.visible && fl.visibleArea.heightRatio < .999 }
}
