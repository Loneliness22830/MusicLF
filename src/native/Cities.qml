import QtQuick
import "cities.js" as Data

// Міста на наближеній планеті. Що ближче — то більше назв; ті, що налізли б одна на одну, чекають ближчого погляду.
Item {
    id: c
    clip: true
    property var globe
    property var all: Data.UA.concat(Data.WORLD)
    readonly property int own: Data.UA.length
    property var spots: []
    opacity: Math.max(0, Math.min(1, (globe.zoom - 1.7) / .9))

    // куди лягає кожне місто; повертає лише видимі
    function place() {
        const g = c.globe, w = width, h = height, k = g.rad, R = g.radius, b = g.lat * k, sb = Math.sin(b), cb = Math.cos(b), lo = g.lon * k, n = rep.count
        for (let i = 0; i < n; i++) {
            const it = rep.itemAt(i); if (!it) continue
            const L = it.lo - lo, z0 = it.ca * Math.cos(L), z = it.sa * sb + z0 * cb
            if (z < (i < own ? .15 : .35)) { it.seen = false; continue }
            const x = g.cx + it.ca * Math.sin(L) * R, y = g.cy - (it.sa * cb - z0 * sb) * R
            it.seen = x > -90 && y > 20 && x < w + 10 && y < h + 20; it.x = Math.round(x); it.y = Math.round(y)
        }
        if (!sorter.running) sorter.start()
    }
    // кому показати назву: спершу більші міста
    function arrange() {
        const rows = {}, z = globe.zoom, most = 5 * Math.pow(z, 1.75)
        for (let i = 0; i < rep.count; i++) {
            const it = rep.itemAt(i); if (!it) continue
            let ok = it.seen && (i < own ? i < most : z > (it.w > 1 ? 1.7 : 2.6)); it.near = i < own ? i < most * 2.2 + 25 : ok
            if (ok) {
                ok = false
                const o = it.side
                for (const sd of [o, 0, 1, 3, 2]) {      // праворуч, ліворуч, знизу, згори: де вільно (спершу — де вже стоїть, щоб не стрибала)
                    const w = it.tw, h = it.th, x0 = sd === 0 ? it.x - 5 : sd === 1 ? it.x - w - 12 : it.x - w / 2 - 2, y0 = sd < 2 ? it.y - h / 2 : sd === 2 ? it.y - h - 5 : it.y - 5
                    const x1 = x0 + w + (sd < 2 ? 17 : 4), y1 = y0 + h + (sd < 2 ? 0 : 10), a = Math.floor(y0 / 24), e = Math.floor(y1 / 24)
                    let free = true
                    for (let r = a; free && r <= e; r++) for (const q of rows[r] || []) if (x0 < q[1] && x1 > q[0] && y0 < q[3] && y1 > q[2]) { free = false; break }
                    if (!free) continue
                    for (let r = a; r <= e; r++) (rows[r] = rows[r] || []).push([x0, x1, y0, y1])
                    it.side = sd; ok = true; break
                }
            }
            it.named = ok
        }
    }
    Timer { id: sorter; interval: 90; onTriggered: c.arrange() }
    Connections { target: c.globe
        function onLonChanged() { c.place() } function onLatChanged() { c.place() } function onRadiusChanged() { c.place() } function onCxChanged() { c.place() } function onCyChanged() { c.place() } }
    Component.onCompleted: { place(); arrange() }

    Repeater {
        id: rep
        model: c.all.length
        Item {
            id: it
            required property int index
            readonly property var d: c.all[index]
            readonly property int w: d[3]
            readonly property real lo: d[1] * Math.PI / 180
            readonly property real sa: Math.sin(d[2] * Math.PI / 180)
            readonly property real ca: Math.cos(d[2] * Math.PI / 180)
            readonly property real tw: label.implicitWidth
            readonly property real th: label.implicitHeight
            property bool seen: false
            property bool near: false          // показувати хоча б крапку
            property bool named: false
            property int side: 0               // де назва: 0 праворуч, 1 ліворуч, 2 згори, 3 знизу
            readonly property bool foreign: index >= c.own
            visible: seen && (near || hh.hovered); z: hh.hovered ? 5 : w
            Rectangle { x: -width / 2; y: x; width: it.w === 3 ? 9 : it.w === 2 ? 7 : it.w === 1 ? 5 : 4; height: width; radius: width / 2; opacity: it.foreign ? .6 : 1
                color: it.w > 1 && !it.foreign || hh.hovered ? Theme.nightAccent : "#ffffff"; border.width: it.w > 1 ? 1.5 : 0; border.color: Theme.night }
            Rectangle { visible: Theme.look === "brut" && label.visible; opacity: label.opacity; x: label.x - 3; y: label.y; width: it.tw + 6; height: it.th; color: Theme.night }      // на друкарських крапках назва без тла не читається
            Txt { id: label; x: it.side === 0 ? 9 : it.side === 1 ? -width - 9 : -width / 2; y: it.side < 2 ? -height / 2 : it.side === 2 ? -height - 4 : 5; visible: opacity > .02; opacity: hh.hovered ? 1 : it.named ? (it.foreign ? .62 : it.w ? 1 : .88) : 0
                Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 160 } }
                text: it.d[0]; elide: Text.ElideNone; color: "#ffffff"; font.pixelSize: it.w === 3 ? 17 : it.w === 2 ? 14 : 12; font.weight: it.w > 1 && !it.foreign ? 600 : 500; style: Text.Outline; styleColor: Theme.a(Theme.night, .85) }
            Rectangle { visible: hh.hovered && !!it.d[4]; x: 5; y: it.side === 3 ? 25 : 13; width: ob.implicitWidth + 14; height: 22; radius: Theme.r(6); color: Theme.mix(Theme.night, Theme.paper, .08); border.color: Theme.nightEdge
                Txt { id: ob; anchors.centerIn: parent; text: it.d[4]; font.pixelSize: 12; color: Theme.paper2 } }
            Item { x: it.named ? Math.min(-8, label.x) : -8; y: it.named ? Math.min(-8, label.y) : -8; width: (it.named ? Math.max(8, label.x + it.tw) : 8) - x; height: (it.named ? Math.max(8, label.y + it.th) : 8) - y; HoverHandler { id: hh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: c.globe.look(it.d[1], it.d[2], Math.min(c.globe.maxZoom, Math.max(14, c.globe.zoom * 1.6))) } }
        }
    }
}
