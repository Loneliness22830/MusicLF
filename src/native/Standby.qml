import QtQuick
import QtQuick.Shapes

// Екран очікування. Усі розміри — у частках макета 1360×990 (u), тож він завжди рівно на все вікно.
Rectangle {
    id: sb
    color: "#04060b"
    property var s: null
    property string per: App.pref("sb_per", "7")
    property real skew: 0
    property real now: Date.now()
    readonly property real u: Math.max(.6, Math.min(width / 1360, height / 990)) * 10
    readonly property color dim: "#8d96ab"
    readonly property color edge: Qt.rgba(130/255, 160/255, 215/255, .17)
    readonly property var bars: [Theme.accent, Theme.good, Theme.plum, Theme.warn]
    function take(r) { if (r.ok) { if (s && !s.old && r.last > s.last) globe.fire(); s = r; const k = r.now - Date.now(); skew = Math.abs(k) < 3000 ? 0 : k; if (r.next && r.next.wait && !r.old) soon.restart() } }
    function load() { App.call("sb", {op: "state"}, take) }
    Component.onCompleted: App.open("sb", null, take)
    Timer { id: soon; interval: 1500; onTriggered: sb.load() }     // хвиля пісні ще рахується
    Connections { target: App; function onRefresh() { sb.load() } }
    Timer { interval: 15000; running: true; repeat: true; onTriggered: sb.load() }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: { sb.now = Date.now(); if (s && s.next) { const d = Math.round((s.next.ts - sb.now - skew) / 1000); if (d < 0 && d > -150 && d % 4 === 0) sb.load() } } }
    readonly property string clock: { const d = new Date(now); return App.p2(d.getHours()) + ":" + App.p2(d.getMinutes()) + ":" + App.p2(d.getSeconds()) }
    readonly property string wait: {
        if (!s) return "—"; if (!s.next) return "немає"
        let x = Math.round((s.next.ts - now - skew) / 1000); if (x <= 0) return "виходить"
        const d = Math.floor(x / 86400); x -= d * 86400
        return (d ? d + " дн. " : "") + App.p2(Math.floor(x / 3600)) + ":" + App.p2(Math.floor(x / 60) % 60) + (d ? "" : ":" + App.p2(x % 60))
    }

    component Glass: Card { from: Qt.rgba(30/255, 43/255, 68/255, .92); to: Qt.rgba(13/255, 19/255, 33/255, .93); border: sb.edge; radius: 1.3 * sb.u }
    component T: Txt { color: "#fff"; font.pixelSize: 1.4 * sb.u }
    component Num: T { property real px: 2 * sb.u; font.pixelSize: px; font.weight: 500; font.letterSpacing: -.02 * px; elide: Text.ElideNone }
    component Info: Item {
        id: inf
        default property alias body: pop.data
        property bool up: false
        property real popW: 260
        property real popH: 60
        width: 1.9 * sb.u; height: width
        Icon { anchors.fill: parent; name: "info"; size: 1.9 * sb.u; color: ih.hovered ? "#fff" : sb.dim }
        HoverHandler { id: ih }
        Rectangle { id: pop; visible: ih.hovered; z: 30; width: inf.popW; height: inf.popH; x: parent.width - width + 4; y: inf.up ? -height - 8 : parent.height + 8; radius: 1 * sb.u; color: "#121a2b"; border.color: sb.edge }
    }
    component Trend: T { property var d; visible: d !== null && d !== undefined; text: d >= 0 ? "▲ +" + d + "%" : "▼ −" + Math.abs(d) + "%"; color: d >= 0 ? Theme.good : Theme.warn; font.weight: 600 }

    Globe {
        id: globe
        anchors.fill: parent
        readonly property real l: 28.2 * sb.u
        readonly property real r: 24.6 * sb.u
        cx: l + (width - l - r) / 2 + 1.2 * sb.u; cy: height * .515
        radius: (flat ? 1 : .775) * Math.min(35 * sb.u, (width - l - r) * .45)
        wave: sb.s ? sb.s.next && sb.s.next.wave || sb.s.wave : ""
        alive: !!sb.s && !!sb.s.next
        part: alive ? Math.max(0, Math.min(1, (sb.s.next.ts - sb.now - sb.skew) / Math.max(60000, sb.s.next.ts - sb.s.next.from))) : 0
    }

    // ---- шапка ----
    Rectangle {
        id: bk
        x: 2.8 * u; y: 3.2 * u; width: 3.6 * u; height: width; radius: .9 * u; color: bkh.hovered ? "#232e48" : "#1a2235"; border.color: edge
        Icon { anchors.centerIn: parent; name: "back"; size: 1.8 * u; color: "#fff"; weight: 2 }
        HoverHandler { id: bkh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: App.hist.length ? App.back() : App.go(App.info.pages[0].key) }
    }
    Num { x: 8.2 * u; y: 3 * u; height: 4 * u; text: "Очікування"; px: 3.5 * u }
    Row {
        x: 2.8 * u; y: 9 * u; spacing: .9 * u
        Repeater {
            model: [["history", "Канал"], ["queue", "Черга"], ["", "Стан"]]
            Row { required property var modelData; required property int index; spacing: .9 * u
                T { visible: index > 0; text: "/"; opacity: .5; font.pixelSize: 1.45 * u }
                T { text: modelData[1]; font.pixelSize: 1.45 * u; font.weight: modelData[0] ? 500 : 600; color: modelData[0] && !ch.hovered ? "#b9c1d2" : "#fff"
                    HoverHandler { id: ch; enabled: !!modelData[0]; cursorShape: Qt.PointingHandCursor } TapHandler { enabled: !!modelData[0]; onTapped: App.go(modelData[0]) } } }
        }
    }
    component Chip: Item {
        property string icon; property string label; property string value
        width: 18 * sb.u; height: 4 * sb.u
        Glass { anchors.fill: parent; radius: .9 * sb.u }
        Icon { x: 1.3 * sb.u; anchors.verticalCenter: parent.verticalCenter; name: parent.icon; size: 1.6 * sb.u; color: sb.dim }
        T { x: 3.8 * sb.u; height: parent.height; text: parent.label; font.pixelSize: 1.35 * sb.u; color: sb.dim }
        T { anchors { right: parent.right; rightMargin: 1.3 * sb.u } height: parent.height; text: parent.value; font.pixelSize: 1.4 * sb.u; font.weight: 600 }
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter; y: 3 * u; spacing: 1 * u; z: 8
        Rectangle {
            id: find
            width: 18 * u; height: 4 * u; radius: .9 * u; color: Qt.rgba(8/255, 12/255, 21/255, .7); border.color: q.activeFocus ? Theme.accent : edge
            property var hits: {
                const t = q.text.trim().toLowerCase(); if (!t) return []
                const a = App.info.pages.filter(p => p.key !== "standby" && p.name.toLowerCase().includes(t)).map(p => ({t: p.name, s: "сторінка", k: p.key}))
                return a.concat(((sb.s && sb.s.up) || []).filter(x => (x.title + " " + x.id).toLowerCase().includes(t)).map(x => ({t: x.title, s: x.when, k: "queue", n: x.id}))).slice(0, 9)
            }
            property int at: 0
            onHitsChanged: at = 0
            function pick(h) { if (!h) return; if (h.n) App.setPref("q_name", h.n); App.go(h.k) }
            Icon { x: 1.3 * u; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 1.6 * u; color: dim }
            TextInput { id: q; anchors { fill: parent; leftMargin: 3.8 * u; rightMargin: 1 * u } verticalAlignment: TextInput.AlignVCenter; clip: true; color: "#fff"; font.family: Theme.font; font.pixelSize: 1.4 * u; selectionColor: Theme.accent
                Keys.onEscapePressed: { text = ""; focus = false } onAccepted: find.pick(find.hits[find.at]); Keys.onDownPressed: find.at = Math.min(find.hits.length - 1, find.at + 1); Keys.onUpPressed: find.at = Math.max(0, find.at - 1) }
            T { visible: !q.text; x: 3.8 * u; height: parent.height; text: "Пошук"; color: dim }
            Rectangle {
                visible: q.activeFocus && !!q.text; y: parent.height + 6; width: Math.max(parent.width, 340); height: Math.max(1, find.hits.length) * 38 + 12; radius: 1.1 * u; color: "#121a2b"; border.color: edge
                T { visible: !find.hits.length; x: 16; height: parent.height; text: "Нічого не знайшлося"; color: dim; font.pixelSize: 13 }
                Column { x: 6; y: 6; Repeater { model: find.hits
                    Rectangle { required property var modelData; required property int index; width: 328; height: 38; radius: 8; color: index === find.at || fh.hovered ? Qt.rgba(1, 1, 1, .08) : "transparent"
                        T { x: 11; height: parent.height; width: 190; text: modelData.t; font.pixelSize: 13 } T { anchors { right: parent.right; rightMargin: 11 } height: parent.height; text: modelData.s; color: dim; font.pixelSize: 13 }
                        HoverHandler { id: fh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: find.pick(modelData) } } } }
            }
        }
        Chip { icon: "clock"; label: "Зараз"; value: sb.clock }
        Chip { icon: "out"; label: "Сьогодні"; value: !s ? "—" : s.today_all ? s.today + " із " + s.today_all : "немає" }
    }
    Row {
        anchors { right: parent.right; rightMargin: 3 * u } y: 3 * u; height: 4 * u; spacing: 1.4 * u; z: 9
        Rectangle {
            readonly property string k: s ? s.status.k : "ok"
            readonly property color c: k === "ok" ? Theme.good : k === "warn" ? Theme.warn : "#ff8585"
            anchors.verticalCenter: parent.verticalCenter; width: bt.implicitWidth + 3.6 * u; height: 2.7 * u; radius: .6 * u; color: Qt.rgba(c.r, c.g, c.b, .2)
            Rectangle { x: 1 * u; anchors.verticalCenter: parent.verticalCenter; width: .8 * u; height: width; radius: width / 2; color: parent.c }
            T { id: bt; x: 2.5 * u; height: parent.height; text: s ? s.status.t.toUpperCase() : "…"; color: parent.c; font.pixelSize: 1.12 * u; font.weight: 700; font.letterSpacing: .5 }
            HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.go("queue") } Tip { text: s ? s.status.tip : ""; shown: bh.hovered }
        }
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 3.9 * u; height: width; radius: width / 2; color: Theme.accent; clip: true
            T { visible: !App.info.logo; anchors.centerIn: parent; text: App.info.name.charAt(0).toUpperCase(); font.weight: 700; font.pixelSize: 1.5 * u }
            RoundImg { visible: !!App.info.logo; anchors.fill: parent; radius: width / 2; source: App.info.logo } }
        T { height: parent.height; text: App.info.name; font.pixelSize: 1.5 * u; font.weight: 600 }
    }
    Row {
        anchors { right: parent.right; rightMargin: 3 * u } y: 10.6 * u; spacing: 1.1 * u; z: 5
        Seg { night: true; cell: Math.max(28, 3.8 * u); value: globe.day; items: [{k: false, icon: "moon", tip: "Ніч: видно вогні міст"}, {k: true, icon: "sun", tip: "День: видно рельєф"}]; onPicked: k => globe.day = k }
        Seg { night: true; cell: Math.max(28, 3.8 * u); value: globe.flat; items: [{k: false, icon: "cube", t: "3D"}, {k: true, icon: "map", t: "2D"}]; onPicked: k => globe.flat = k }
    }

    // ---- ліва колонка ----
    Item {
        x: 2.8 * u; y: 18.8 * u; width: 25.4 * u; height: parent.height - y - 3.6 * u
        opacity: s ? 1 : .35
        Behavior on opacity { NumberAnimation { duration: 250 } }
        Item {
            id: total
            width: parent.width; height: 11.4 * u; z: 4
            readonly property var p: s ? s.h.periods[per] : null
            Glass { anchors.fill: parent }
            T { x: 2.2 * u; y: 1.9 * u; text: s && !s.h.has_views ? "Вийшло" : "Перегляди"; color: dim }
            Row { anchors { right: parent.right; rightMargin: 2.2 * u } y: 1.9 * u; spacing: .6 * u
                T { text: ({"7": "7 днів", "30": "30 днів", "365": "Рік"})[per]; color: "#c3cadb"; font.pixelSize: 1.35 * u }
                Icon { name: "chevron"; size: 1.2 * u; color: "#c3cadb"; anchors.verticalCenter: parent.verticalCenter }
                HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: menu.visible = !menu.visible } }
            Num { x: 2.2 * u; y: 5.3 * u; text: total.p ? App.num(total.p[0]) : "—"; px: 3.3 * u }
            Shape { x: parent.width - 8.4 * u; y: 5.4 * u; width: 6.2 * u; height: 3.6 * u; preferredRendererType: Shape.CurveRenderer
                ShapePath { strokeColor: Theme.good; strokeWidth: 1.6; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathSvg { path: total.p ? App.smooth(App.scale(total.p[1], 6.2 * u, .3 * u, 3.3 * u)) : "M0,0" } } }
            Rectangle { id: menu; visible: false; x: parent.width - width - 1.4 * u; y: 4.4 * u; width: 150; height: 3 * 34 + 12; radius: 1 * u; color: "#121a2b"; border.color: edge
                Column { x: 6; y: 6; Repeater { model: [["7", "7 днів"], ["30", "30 днів"], ["365", "Рік"]]
                    Rectangle { required property var modelData; width: 138; height: 34; radius: 7; color: mh.hovered || per === modelData[0] ? Qt.rgba(1, 1, 1, .08) : "transparent"; T { x: 11; height: parent.height; text: modelData[1]; font.pixelSize: 13 }
                        HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: { per = modelData[0]; App.setPref("sb_per", per); menu.visible = false } } } } } }
        }
        Column {
            spacing: 2.2 * u; y: total.height + (sum.y - total.height - height) / 2
            Repeater {
                model: [["send", "У Telegram", "tg", Theme.accent, "#ffffff", "queue", "Уже відкладено в Telegram — вийдуть самі, навіть без комп'ютера"], ["done", "Опубліковано", "total", Theme.good, "#0a0f1c", "history", "Усього вийшло в канал"], ["batch", "У черзі", "queue", Theme.warn, "#0a0f1c", "queue", "Чекають у черзі програми"]]
                Row { required property var modelData; spacing: 1.6 * u
                    Rectangle { width: 5.2 * u; height: width; radius: 1 * u; color: modelData[3]; scale: kh.hovered ? 1.05 : 1; Behavior on scale { NumberAnimation { duration: 120 } }
                        Icon { anchors.centerIn: parent; name: modelData[0]; size: 2.4 * u; color: modelData[4]; weight: 1.8 } }
                    Column { anchors.verticalCenter: parent.verticalCenter; spacing: .2 * u
                        T { text: modelData[1]; color: dim; font.pixelSize: 1.35 * u } T { text: s ? App.num(s[modelData[2]]) : "—"; font.pixelSize: 1.95 * u; font.weight: 600 } }
                    HoverHandler { id: kh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.go(modelData[5]) } Tip { text: modelData[6]; shown: kh.hovered } }
            }
        }
        Column {
            id: sum
            anchors.bottom: parent.bottom; width: parent.width + 40
            readonly property var m: s ? s.h.month : null
            readonly property var y1: s ? s.h.year : null
            T { text: "ПОСТИ"; font.pixelSize: 1.6 * u; font.weight: 700; font.letterSpacing: 1; bottomPadding: 1.4 * u }
            T { text: "За 30 днів"; color: dim }
            Row { spacing: 1.2 * u; Num { id: mn; text: sum.m ? App.num(sum.m.n) : "—"; px: 4 * u } Trend { d: sum.m ? sum.m.d : null; anchors.baseline: mn.baseline } }
            T { text: !sum.m ? " " : sum.m.prev ? "Було " + App.num(sum.m.prev) + " за попередні 30 днів" : "Порівняння з’явиться за місяць"; color: "#717a90"; font.pixelSize: 1.2 * u }
            Item { width: 1; height: 1.6 * u } Rectangle { width: 17.6 * u; height: 1; color: Qt.rgba(1, 1, 1, .14) } Item { width: 1; height: 1.5 * u }
            T { text: "За рік"; color: dim }
            Row { spacing: 1.2 * u; Num { id: yn; text: sum.y1 ? App.num(sum.y1.n) : "—"; px: 4 * u } Trend { d: sum.y1 ? sum.y1.d : null; anchors.baseline: yn.baseline } }
            T { text: !sum.y1 ? " " : sum.y1.prev ? "Було " + App.num(sum.y1.prev) + " роком раніше" : s.h.first ? "Перший пост — " + s.h.first : "Публікацій ще не було"; color: "#717a90"; font.pixelSize: 1.2 * u }
        }
    }

    // ---- наступний пост ----
    Item {
        x: 29.8 * u; y: parent.height - height - 12.4 * u; width: 28 * u; height: 15.4 * u; z: 6
        Glass { anchors.fill: parent }
        Rectangle { x: 2.1 * u; y: 2.4 * u; width: 1 * u; height: width; radius: width / 2; color: s && !s.next ? Theme.warn : Theme.good }
        T { x: 4.1 * u; y: 1.9 * u; text: "Наступний пост" + (s && s.next && s.next.ts > sb.now + sb.skew ? " через" : ""); font.weight: 600 }
        Num { x: 2.1 * u; y: 5.4 * u; text: sb.wait; px: 3.9 * u }
        T { x: 2.1 * u; y: 11.5 * u; width: parent.width - 4 * u; text: !s ? " " : s.next ? s.next.when + " · " + s.next.title : "Додай пост або признач йому час"; color: "#c9d1e2" }
        Info { anchors { right: parent.right; rightMargin: 1.6 * u } y: 1.7 * u; up: true; popW: 340; popH: Math.max(1, (s ? Math.min(6, s.up.length) : 1)) * 27 + 20
            Column { x: 14; y: 10; Repeater { model: s ? s.up.slice(0, 6) : []; Item { required property var modelData; width: 312; height: 27; T { height: 27; width: 185; text: modelData.title; color: "#c9d1e2"; font.pixelSize: 13 } T { anchors.right: parent.right; height: 27; text: modelData.when; font.weight: 600; font.pixelSize: 13 } } }
                T { visible: !!s && !s.up.length; height: 27; text: "Нічого не заплановано"; color: "#c9d1e2"; font.pixelSize: 13 } } }
    }

    // ---- кільця ----
    component Ring: Item {
        id: rg
        property real pct: 0; property string label; property color c; property string tip
        width: 9.8 * sb.u; height: width
        property real shown: pct
        Behavior on shown { NumberAnimation { duration: Theme.motion ? 800 : 0; easing.type: Easing.OutCubic } }
        Rectangle { anchors.fill: parent; radius: width / 2; color: Qt.rgba(5/255, 8/255, 15/255, .72) }
        Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: Qt.rgba(1, 1, 1, .2); strokeWidth: .36 * sb.u; fillColor: "transparent"; PathAngleArc { centerX: rg.width / 2; centerY: centerX; radiusX: rg.width * .46; radiusY: radiusX; startAngle: 0; sweepAngle: 360 } }
            ShapePath { strokeColor: rg.shown > 0 ? rg.c : "transparent"; strokeWidth: .36 * sb.u; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: rg.width / 2; centerY: centerX; radiusX: rg.width * .46; radiusY: radiusX; startAngle: -90; sweepAngle: Math.min(359.9, rg.shown * 3.6) } } }
        Column { anchors.centerIn: parent; Num { anchors.horizontalCenter: parent.horizontalCenter; text: Math.round(rg.shown) + "%"; px: 2.4 * sb.u } T { anchors.horizontalCenter: parent.horizontalCenter; text: rg.label; font.pixelSize: 1.12 * sb.u; color: "#a4adc0" } }
        HoverHandler { id: rh } Tip { text: rg.tip; shown: rh.hovered }
    }
    Row {
        anchors { right: parent.right; rightMargin: 27.6 * u; bottom: parent.bottom; bottomMargin: 2.8 * u } spacing: 1.8 * u; z: 4
        Ring { pct: s && s.today_all ? s.today / s.today_all * 100 : 0; label: "Сьогодні"; c: Theme.warn; tip: s ? "Сьогодні вийшло " + s.today + " із " + s.today_all : "" }
        Ring { pct: s ? s.week_days / 7 * 100 : 0; label: "Тиждень"; c: Theme.good; tip: s ? "Пости заплановано на " + s.week_days + " із 7 найближчих днів" : "" }
    }

    // ---- права колонка ----
    Item {
        id: area
        anchors { right: parent.right; rightMargin: 3 * u } y: 18.8 * u; width: 21.6 * u; height: 21.8 * u; z: 5; opacity: s ? 1 : .35
        readonly property var a: s ? s.area : null
        readonly property var pts: a && a.pts.length ? App.scale(a.pts, width - 2, 3 * u, 8.4 * u) : [[0, 5 * u], [width - 2, 5 * u]]
        readonly property string line: App.smooth(pts)
        readonly property int k: pts.length > 1 ? Math.max(1, Math.round((pts.length - 1) * .72)) : 0
        Glass { anchors.fill: parent }
        Item {
            x: 1; width: parent.width - 2; y: parent.height - 12.4 * u; height: 12.4 * u - 1
            Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                ShapePath { strokeWidth: -1; fillGradient: LinearGradient { x1: 0; y1: 0; x2: 0; y2: 12 * u; GradientStop { position: 0; color: Theme.a(Theme.good, .34) } GradientStop { position: 1; color: Theme.a(Theme.good, 0) } }
                    PathSvg { path: area.line + ` L${area.width - 2},${11.2 * u} Q${area.width - 2},${12.4 * u - 1} ${area.width - 1.4 * u},${12.4 * u - 1} L${1.3 * u},${12.4 * u - 1} Q0,${12.4 * u - 1} 0,${11.2 * u} Z` } }
                ShapePath { strokeColor: Theme.good; strokeWidth: 1.6; fillColor: "transparent"; PathSvg { path: area.line } } }
            Rectangle { visible: !!area.a && area.a.d !== null; x: area.pts[area.k][0] - 4; y: area.pts[area.k][1] - 5; width: .9 * u; height: width; radius: width / 2; color: "#dff6ff"; border.color: "#17324a"; border.width: 2
                Rectangle { x: -width - 2; y: -height - 1; width: fl.implicitWidth + 1.6 * u; height: 2.6 * u; radius: .6 * u; color: area.a && area.a.d < 0 ? Theme.warn : Theme.good
                    T { id: fl; anchors.centerIn: parent; text: area.a ? (area.a.d < 0 ? "↓ " : "↑ ") + Math.abs(area.a.d) + "%" : ""; color: "#0d1a08"; font.pixelSize: 1.2 * u; font.weight: 700 } } }
        }
        T { x: 2.2 * u; y: 1.9 * u; text: area.a ? area.a.title : "…"; color: dim }
        Num { x: 2.2 * u; y: 4.7 * u; text: area.a ? App.num(area.a.value) : "—"; px: 3.3 * u }
        Info { anchors { right: parent.right; rightMargin: 1.6 * u } y: 1.7 * u; popW: 230; popH: 60
            T { x: 14; y: 10; color: "#c9d1e2"; font.pixelSize: 13; text: area.a ? area.a.tip + ": " + (area.a.diff >= 0 ? "+" : "−") + App.num(Math.abs(area.a.diff)) : "" }
            T { x: 14; y: 31; color: dim; font.pixelSize: 13; text: area.a ? (area.a.days[0] || "") + " — " + (area.a.days[area.a.days.length - 1] || "") : "" } }
    }
    Item {
        id: qty
        anchors { right: parent.right; rightMargin: 3 * u; bottom: parent.bottom; bottomMargin: 2.8 * u } width: 21.6 * u; height: Math.min(43 * u, parent.height - 18.8 * u - 21.8 * u - 4.8 * u); opacity: s ? 1 : .35
        readonly property var parts: s ? s.h.parts : []
        readonly property real most: Math.max(1, ...parts.map(p => p.pct))
        Glass { anchors.fill: parent }
        Num { x: 2.2 * u; y: 2.2 * u; text: "Коли виходить"; px: 2 * u }
        Icon { anchors { right: parent.right; rightMargin: 2.2 * u } y: 2.3 * u; name: "out"; size: 1.8 * u; color: oh.hovered ? Theme.link : "#dfe5f2"; HoverHandler { id: oh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.go("history") } }
        T { x: 2.2 * u; y: 5.5 * u; text: "Пости за часом доби"; color: dim }
        Row {
            id: bars
            x: 2.2 * u; y: 8.6 * u; height: parent.height - y - leg.height - 5.1 * u; spacing: 1.3 * u
            Repeater { model: qty.parts
                Item { required property var modelData; required property int index; width: (qty.width - 4.4 * u - 3.9 * u) / 4; height: bars.height
                    Rectangle { id: br; anchors.bottom: parent.bottom; width: parent.width; radius: .5 * u; color: sb.bars[index]; height: Math.max(.4 * u, (parent.height - 2.6 * u) * modelData.pct / qty.most); Behavior on height { NumberAnimation { duration: Theme.motion ? 700 : 0; easing.type: Easing.OutCubic } } }
                    T { anchors { bottom: br.top; bottomMargin: .7 * u; horizontalCenter: parent.horizontalCenter } text: String(modelData.pct).replace(".", ",") + "%"; font.pixelSize: 1.28 * u; font.weight: 600; elide: Text.ElideNone }
                    HoverHandler { id: hh } Tip { text: modelData.name + ": " + modelData.n + " постів за 90 днів"; shown: hh.hovered } } }
        }
        Rectangle { x: 1; width: parent.width - 2; height: 1; y: leg.y - 1.6 * u; color: Qt.rgba(1, 1, 1, .1) }
        Column { id: leg; x: 2.2 * u; width: parent.width - 4.4 * u; anchors { bottom: parent.bottom; bottomMargin: 1.6 * u } spacing: .6 * u
            Repeater { model: qty.parts; Item { required property var modelData; required property int index; width: leg.width; height: 2.3 * u
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: .8 * u; height: width; radius: width / 2; color: sb.bars[index] } T { x: 1.9 * u; height: parent.height; text: modelData.name; font.pixelSize: 1.35 * u }
                T { anchors.right: parent.right; height: parent.height; text: modelData.avg !== null ? "≈ " + App.num(modelData.avg) + " перегл." : modelData.n + " пост."; color: dim; font.pixelSize: 1.25 * u } } } }
    }
}
