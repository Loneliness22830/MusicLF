import QtQuick

// Провідник: згори відео з папки video (значки з кадром), знизу пісні з music, праворуч — вибраний файл
Item {
    id: f
    property var s: null
    property string sel
    property string find: ""
    property string sort: App.pref("fv_sort", "date")
    property bool desc: App.pref("fv_desc", true)
    property bool mute: false          // лише відео без звуку
    property bool ask: false
    property bool lab: false           // додаємо звук
    property string shut: App.pref("fv_shut", "")
    property var vids: []
    property var songs: []
    readonly property var v: s ? s.videos.find(x => x.rel === sel) || null : null
    readonly property var g: s ? s.songs.find(x => x.rel === sel) || null : null
    readonly property var pr: v ? s.probe[v.rel] || null : null
    readonly property int silent: s ? s.videos.filter(x => (s.probe[x.rel] || {}).sil).length : 0
    function act(op, extra, then) { App.call("fv", Object.assign({op: op}, extra || {}), r => { if (r.videos) take(r); else if (r.probe) { s = Object.assign({}, s, {probe: r.probe}); fill() } if (then) then(r) }) }
    function take(r) { s = r; if (!v && !g) { sel = r.videos.length ? "" : ""; lab = false } fill() }
    function size(b) { return b >= 1e9 ? (b / 1e9).toFixed(1).replace(".", ",") + " ГБ" : b >= 1e6 ? (b / 1e6).toFixed(b >= 1e8 ? 0 : 1).replace(".", ",") + " МБ" : Math.max(1, Math.round(b / 1e3)) + " КБ" }
    function date(t) { const d = new Date(t * 1000); return App.p2(d.getDate()) + "." + App.p2(d.getMonth() + 1) + "." + d.getFullYear() + " " + App.p2(d.getHours()) + ":" + App.p2(d.getMinutes()) }
    function fill() {
        const q = find.toLowerCase(), dur = x => x.d !== undefined ? x.d : (s.probe[x.rel] || {}).dur || 0
        const go = l => { const k = {name: (a, b) => a.name.localeCompare(b.name, "uk", {numeric: true}), date: (a, b) => a.m - b.m, size: (a, b) => a.size - b.size, dur: (a, b) => dur(a) - dur(b)}[sort]; const o = l.filter(x => !q || (x.name + " " + (x.t || "") + " " + (x.a || "")).toLowerCase().includes(q)).sort(k); return desc ? o.reverse() : o }
        const y1 = grid.contentY, y2 = list.contentY
        vids = go(s.videos.filter(x => !mute || (s.probe[x.rel] || {}).sil)); songs = go(s.songs.slice())
        grid.contentY = Math.max(0, Math.min(y1, grid.contentHeight - grid.height)); list.contentY = Math.max(0, Math.min(y2, list.contentHeight - list.height))
        poll.interval = s.videos.some(x => !s.probe[x.rel]) ? 1600 : s.busy.length ? 4000 : 30000; if(App.visualActive)poll.restart()
    }
    function choose(rel) { if (rel === sel) return; sel = rel; ask = false; lab = false; App.stopSounds() }
    function toggleShut(k) { shut = shut === k ? "" : k; App.setPref("fv_shut", shut) }
    onFindChanged: searchLater.restart()
    Timer { id:searchLater; interval:100; onTriggered:if(f.s)f.fill() }
    onSortChanged: { App.setPref("fv_sort", sort); if (s) fill() }
    onDescChanged: { App.setPref("fv_desc", desc); if (s) fill() }
    onMuteChanged: if (s) fill()
    Component.onCompleted: App.open("fv", null, r => { if (r.videos) take(r) })
    Connections { target: App; function onRefresh() { if(App.visualActive)act("state") } function onVisualActiveChanged(){if(App.visualActive && f.s)f.act("state");else poll.stop()} }
    Timer { id: poll; interval: 30000; onTriggered: { if (!App.visualActive) return; if (interval < 2000) f.act("probe"); else f.act("state") } }

    Head {
        x: 34; y: 26; width: parent.width - 68; title: "Провідник"; sub: f.s ? "Файли для постів: папки «" + f.s.dirs.video + "» і «" + f.s.dirs.music + "»" + (f.s.busy.length ? " · ще копіюються: " + f.s.busy.length : "") : ""
        Field { icon: "search"; hint: "Пошук у папках"; width: 200; implicitHeight: 36; onEdited: t => f.find = t }
        Drop { height: 36; tip: "Порядок файлів"; value: f.sort; text: ({name: "За назвою", date: "За датою", size: "За розміром", dur: "За тривалістю"})[f.sort] + (f.desc ? " ↓" : " ↑"); items: [{k: "name", t: "Назва"}, {k: "date", t: "Дата зміни"}, {k: "size", t: "Розмір"}, {k: "dur", t: "Тривалість"}]; onPicked: k => { if (k === f.sort) f.desc = !f.desc; else { f.desc = k !== "name"; f.sort = k } } }
        Drop { height: 36; icon: "files"; text: "Папки"; menuWidth: 230; items: [{k: "video", t: "Відкрити папку відео", icon: "film"}, {k: "music", t: "Відкрити папку пісень", icon: "note"}, {k: "sounds", t: "Відкрити папку звуків", icon: "wave"}]; onPicked: k => f.act("open", {which: k}) }
        Btn { icon: "refresh"; implicitHeight: 36; tip: "Перечитати папки"; onClicked: f.act("refresh") }
    }

    Item {
        id: win
        x: 34; y: 108; width: parent.width - 68 - side.width - 14; height: parent.height - y - 26; visible: !!f.s
        Card { anchors.fill: parent; radius: Theme.r(16); }
        component Cap: Item { id: cp; property string k; property string t; property string n; default property alias extra: er.data; width: win.width; height: 46
            Row { x: 14; height: parent.height; spacing: 9; Icon { name: "chevron"; size: 13; color: Theme.muted; weight: 2.2; anchors.verticalCenter: parent.verticalCenter; rotation: f.shut === cp.k ? -90 : 0 } Txt { height: 46; text: cp.t; font.family: Theme.head; font.weight: Theme.hw; font.capitalization: Theme.hcaps; font.wordSpacing: Theme.ws; font.pixelSize: Theme.px(21, 15) } Txt { height: 46; text: cp.n; color: Theme.muted; font.pixelSize: 13 }
                HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: f.toggleShut(cp.k) } }
            Row { id: er; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 8 } }
        readonly property real room: height - 92 - 1
        readonly property real vh: f.shut === "v" ? 0 : f.shut === "m" ? room : Math.round(room * .56)

        Cap { id: c1; k: "v"; t: "Відео"; n: f.s ? f.vids.length + (f.vids.length !== f.s.videos.length ? " із " + f.s.videos.length : "") + (f.s.videos.length ? " · " + f.size(f.s.videos.reduce((a, x) => a + x.size, 0)) : "") : ""
            Pick { visible: f.silent > 0 || f.mute; height: 28; icon: "mute"; text: "без звуку: " + f.silent; on: f.mute; tip: "Показати лише відео без звуку. У «Пакетно» вони не пропонуються, поки не додаси звук"; onClicked: f.mute = !f.mute } }
        GridView {
            id: grid
            readonly property int cols: Math.max(2, Math.floor(width / 158))
            x: 10; y: 46; width: win.width - 24; height: win.vh; clip: true; visible: height > 10; model: f.vids; boundsBehavior: Flickable.StopAtBounds; cellWidth: Math.floor(width / cols); cellHeight: cellWidth * .72 + 46; cacheBuffer: 200
            delegate: Item { id: tl; required property var modelData; readonly property var p: f.s.probe[modelData.rel] || null; width: grid.cellWidth; height: grid.cellHeight
                Rectangle { anchors { fill: parent; margins: 3 } radius: Theme.r(12); color: f.sel === tl.modelData.rel ? Theme.a(Theme.accent, .24) : th.hovered ? Theme.a(Theme.text, .06) : "transparent"; border.width: f.sel === tl.modelData.rel ? 1 : 0; border.color: Theme.accent; opacity: tl.modelData.dup ? .6 : 1
                    Rectangle { id: im; x: 6; y: 6; width: parent.width - 12; height: width * .7; radius: Theme.r(9); color: Theme.box; Icon { anchors.centerIn: parent; visible: !ri.ready; name: "film"; size: 24; color: Theme.faint } RoundImg { id: ri; anchors.fill: parent; radius: Theme.r(9); source: tl.p ? tl.p.th : "" }
                        Rectangle { visible: !!tl.p && tl.p.dur > 0; anchors { right: parent.right; bottom: parent.bottom; margins: 5 } width: dt.implicitWidth + 11; height: 18; radius: Theme.r(6); color: Qt.rgba(0, 0, 0, .66); Txt { id: dt; anchors.centerIn: parent; text: tl.p ? App.dur(tl.p.dur) : ""; font.pixelSize: 11; font.weight: 600; color: "#fff" } }
                        Rectangle { visible: !!tl.p && !!tl.p.sil; x: 5; y: 5; width: 22; height: 20; radius: Theme.r(6); color: Theme.warn; Icon { anchors.centerIn: parent; name: "mute"; size: 13; color: "#1b1300"; weight: 2 } } }
                    Txt { x: 8; anchors { top: im.bottom; topMargin: 4 } width: parent.width - 16; text: tl.modelData.name; font.pixelSize: 12; font.weight: 500; elide: Text.ElideMiddle; horizontalAlignment: Text.AlignHCenter }
                    Txt { x: 8; anchors { top: im.bottom; topMargin: 20 } width: parent.width - 16; text: f.size(tl.modelData.size) + (tl.modelData.dup ? " · у пості" : ""); font.pixelSize: 11; color: Theme.muted; horizontalAlignment: Text.AlignHCenter } }
                HoverHandler { id: th; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: f.choose(tl.modelData.rel); onDoubleTapped: { f.choose(tl.modelData.rel); vb.start() } } Tip { text: tl.modelData.name; shown: th.hovered } }
        }
        Bar { view: grid; visible: grid.visible && grid.visibleArea.heightRatio < .999 }
        Txt { visible: grid.visible && !f.vids.length; anchors.centerIn: grid; text: f.s && f.s.videos.length ? "Нічого не знайдено" : "Відео поки немає. Поклади mp4 у папку «" + (f.s ? f.s.dirs.video : "") + "»"; color: Theme.muted }
        Rectangle { y: c2.y; width: parent.width; height: 1; color: Theme.line }

        Cap { id: c2; y: 46 + win.vh; k: "m"; t: "Пісні"; n: f.s ? f.songs.length + (f.songs.length !== f.s.songs.length ? " із " + f.s.songs.length : "") + (f.s.songs.length ? " · " + f.size(f.s.songs.reduce((a, x) => a + x.size, 0)) : "") : "" }
        ListView {
            id: list
            x: 10; y: c2.y + 46; width: win.width - 24; height: win.height - y - 6; clip: true; visible: height > 10; model: f.songs; boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle { id: sr; required property var modelData; width: list.width - 10; height: 48; radius: Theme.r(10); color: f.sel === modelData.rel ? Theme.a(Theme.accent, .24) : sh.hovered ? Theme.a(Theme.text, .05) : "transparent"; opacity: modelData.dup ? .6 : 1
                HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: f.choose(sr.modelData.rel); onDoubleTapped: App.playSong(sr.modelData.u) }
                Song { x: 6; width: parent.width - 12; side: 40; m: sr.modelData; note: sr.modelData.dup ? "уже в пості" : ""
                    Txt { visible: list.width > 620; anchors.verticalCenter: parent.verticalCenter; width: 112; horizontalAlignment: Text.AlignRight; text: f.date(sr.modelData.m); font.pixelSize: 12; color: Theme.muted }
                    Txt { visible: list.width > 520; anchors.verticalCenter: parent.verticalCenter; width: 62; horizontalAlignment: Text.AlignRight; text: f.size(sr.modelData.size); font.pixelSize: 12; color: Theme.muted } } }
        }
        Bar { view: list; visible: list.visible && list.visibleArea.heightRatio < .999 }
        Txt { visible: list.visible && !f.songs.length; anchors.centerIn: list; text: f.s && f.s.songs.length ? "Нічого не знайдено" : "Пісень поки немає. Поклади mp3 у папку «" + (f.s ? f.s.dirs.music : "") + "»"; color: Theme.muted }
    }

    // ---------------- вибраний файл ----------------
    Item {
        id: side
        visible: !!f.s; anchors { right: parent.right; rightMargin: 34 } y: 108; width: Math.max(290, Math.min(400, f.width * .3)); height: win.height
        Card { anchors.fill: parent; radius: Theme.r(16); }
        PulseWave {
            anchors.horizontalCenter: parent.horizontalCenter
            y: emptyHint.y + 20 - height/2; width: parent.width - 36
            height: Math.min(158, width*.23, parent.height*.4)
            visible: emptyHint.visible; hollow: true; opacity: .87
        }
        Column { id: emptyHint; visible: !f.v && !f.g; anchors.centerIn: parent; spacing: 9; width: parent.width - 50
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "files"; size: 38; color: Theme.ico; weight: 1.2 } Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Обери відео чи пісню"; color: Theme.muted } }
        Item {
            visible: (!!f.v || !!f.g) && !f.lab; anchors { fill: parent; margins: 16 }
            VideoBox { id: vb; visible: !!f.v; width: parent.width; height: Math.min(wide ? width * 9 / 16 : 420, parent.height - info.height - 14); path: f.v ? App.root(f.v.rel) : ""; thumb: f.pr ? f.pr.th : ""; key: f.v ? f.v.rel + f.v.size : "" }
            Rectangle { id: sc; visible: !!f.g; anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(parent.width, parent.height - info.height - 14, 320); height: width; radius: Theme.r(14); color: Theme.box
                Icon { anchors.centerIn: parent; visible: !gcv.ready; name: "note"; size: 56; color: Theme.faint; weight: 1.1 } RoundImg { id: gcv; songTitle: f.g && f.g.t || ""; anchors.fill: parent; radius: Theme.r(14); source: f.g ? f.g.c : "" }
                Rectangle { readonly property bool on: !!f.g && App.songOn && App.song === f.g.u; anchors.centerIn: parent; width: 58; height: 58; radius: Theme.r(29); color: gh.hovered || on ? Theme.accent : Qt.rgba(0, 0, 0, .55); Icon { anchors.centerIn: parent; name: parent.on ? "pause" : "play"; size: 28; color: "#fff" } HoverHandler { id: gh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.playSong(f.g.u) } } }
            Column {
                id: info
                y: (f.v ? vb.height : sc.height) + 14; width: parent.width; spacing: 6
                Txt { width: parent.width; text: f.v ? f.v.name : f.g ? f.g.t : ""; font.pixelSize: 16; font.weight: 600; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 2 }
                Txt { width: parent.width; visible: !!f.g; text: f.g ? (f.g.a || "виконавця не вказано") + " · " + f.g.name : ""; color: Theme.muted; font.pixelSize: 13; elide: Text.ElideMiddle }
                Txt { width: parent.width; color: Theme.muted; font.pixelSize: 13; text: { const x = f.v || f.g; if (!x) return ""; const d = f.v ? (f.pr ? f.pr.dur : 0) : x.d; return [d ? App.dur(d) : "", f.size(x.size), "змінено " + f.date(x.m)].filter(t => t).join(" · ") } }
                Row { spacing: 6; visible: tg1.visible || tg2.visible; Tag { id: tg1; visible: !!f.pr && !!f.pr.sil; text: f.pr && f.pr.quiet ? "звукова доріжка порожня" : "без звуку"; ink: Theme.warnInk } Tag { id: tg2; visible: !!(f.v || f.g) && (f.v || f.g).dup; text: "уже в пості черги"; ink: Theme.link } }
                Item { width: 1; height: 4 }
                Flow { width: parent.width; spacing: 7; visible: !f.ask
                    Btn { visible: !!f.v; icon: "wave"; kind: f.pr && f.pr.sil ? "acc" : "solid"; text: f.pr && f.pr.sil ? "Додати звук" : "Замінити звук"; onClicked: { App.freeFiles(); f.lab = true } }
                    Btn { icon: "new"; text: "У новий пост"; tip: "Файл переїде в чернетку «Нового поста». Прибереш звідти — повернеться"; onClicked: { App.freeFiles(); App.call("np", {op: "add", paths: [App.root(f.sel)]}, r => App.go("new")) } }
                    Btn { icon: "files"; tip: "Показати в папці"; onClicked: f.act("reveal", {rel: f.sel}) }
                    Btn { icon: "trash"; kind: "red"; tip: "У кошик (тиждень можна відновити)"; onClicked: f.ask = true } }
                Rectangle { visible: f.ask; width: parent.width; height: 40; radius: Theme.r(10); color: Theme.a(Theme.bad, .16); Txt { x: 13; height: 40; text: "Прибрати файл у кошик?"; font.pixelSize: 13; font.weight: 500 }
                    Row { anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } spacing: 4; Btn { text: "Так"; kind: "redfill"; implicitHeight: 28; onClicked: { f.ask = false; App.freeFiles(); f.act("trash", {rel: f.sel}) } } Btn { text: "Ні"; kind: "ghost"; implicitHeight: 28; onClicked: f.ask = false } } }
            }
        }
        Loader { anchors { fill: parent; margins: 1 } active: f.lab && !!f.v; sourceComponent: SoundLab { video: f.v; probe: f.pr; onClosed: f.lab = false; onMade: r => { f.take(r); f.lab = false } } }
    }
    Spin { anchors.centerIn: parent; visible: !f.s }
}
