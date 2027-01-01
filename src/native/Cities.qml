import QtQuick
import "cities.js" as Data

// Only visible, useful cities get a scene-graph delegate. The original list
// contained ~730 Text/HoverHandler items and was projected synchronously on
// every camera property change (up to five passes per animation frame).
Item {
    id: c
    objectName: "globeCityOverlay"
    clip: true
    property var globe
    property var all: Data.UA.concat(Data.WORLD)
    readonly property int own: Data.UA.length
    readonly property int poolLimit: 160
    readonly property int renderedCount: spots.length
    readonly property int allocatedCount: rep.count
    property var points: []
    property var spots: []
    property int projectionCount: 0
    opacity: Math.max(0, Math.min(1, (globe.zoom - 1.7) / .9))

    function initPoints() {
        points = all.map((d, i) => ({
            d: d, i: i, lo: d[1]*Math.PI/180,
            sa: Math.sin(d[2]*Math.PI/180), ca: Math.cos(d[2]*Math.PI/180)
        }))
    }
    function schedule() { if (globe.zoom>1.7 && !projection.running) projection.start() }

    // Project and cull plain JS records; high-priority names come first.
    // Bounded objects remain stable while camera updates are coalesced.
    function place() {
        if (!points.length || !globe || width<=0 || height<=0) return
        const g=globe, w=width, h=height, k=g.rad, R=g.radius, b=g.lat*k, sb=Math.sin(b), cb=Math.cos(b), lo=g.lon*k
        const z=g.zoom, most=5*Math.pow(z,1.75), near=most*2.2+25
        const result=[]
        for (const v of points) {
            const foreign=v.i>=own, canName=foreign ? z>(v.d[3]>1?1.7:2.6) : v.i<most
            if (foreign ? !canName : v.i>=near) continue
            const L=v.lo-lo, z0=v.ca*Math.cos(L)
            if (v.sa*sb+z0*cb<(foreign?.35:.15)) continue
            const x=Math.round(g.cx+v.ca*Math.sin(L)*R), y=Math.round(g.cy-(v.sa*cb-z0*sb)*R)
            if (x<=-90 || y<=20 || x>=w+10 || y>=h+20) continue
            result.push({i:v.i,d:v.d,x:x,y:y,foreign:foreign,canName:canName})
            if (result.length>=poolLimit) break
        }
        spots=result
        projectionCount++
        if (!sorter.running) sorter.start()
    }
    // Labels use real font/layout widths once visible; their collision pass
    // touches only the rendered candidates instead of the entire world list.
    function arrange() {
        const rows={}
        for (let i=0;i<spots.length;i++) {
            const it=rep.itemAt(i); if(!it) continue
            let ok=it.spot.canName
            if(ok) {
                ok=false
                const o=it.side
                for(const sd of [o,0,1,3,2]) {
                    const w=it.tw,h=it.th,x0=sd===0?it.x-5:sd===1?it.x-w-12:it.x-w/2-2,y0=sd<2?it.y-h/2:sd===2?it.y-h-5:it.y-5
                    const x1=x0+w+(sd<2?17:4),y1=y0+h+(sd<2?0:10),a=Math.floor(y0/24),e=Math.floor(y1/24)
                    let free=true
                    for(let r=a;free&&r<=e;r++) for(const q of rows[r]||[]) if(x0<q[1]&&x1>q[0]&&y0<q[3]&&y1>q[2]){free=false;break}
                    if(!free)continue
                    for(let r=a;r<=e;r++)(rows[r]=rows[r]||[]).push([x0,x1,y0,y1])
                    it.side=sd;ok=true;break
                }
            }
            it.named=ok
        }
    }
    Timer { id: projection; interval: c.globe.interacting ? 45 : 70; onTriggered: c.place() }
    Timer { id: sorter; interval: 100; onTriggered: c.arrange() }
    Connections { target: c.globe
        function onLonChanged(){c.schedule()} function onLatChanged(){c.schedule()} function onRadiusChanged(){c.schedule()}
        function onCxChanged(){c.schedule()} function onCyChanged(){c.schedule()}
    }
    onWidthChanged:schedule()
    onHeightChanged:schedule()
    Component.onCompleted:{initPoints();schedule()}

    Repeater {
        id: rep
        // Grow once as needed (in modest chunks); no hundreds of delegates on
        // entry. Keep the allocated pool while this overlay is alive.
        model: cityPool
        Item {
            id: it
            required property int index
            readonly property var spot: index<c.spots.length ? c.spots[index] : null
            readonly property int cityId: spot ? spot.i : -1
            readonly property var d: spot ? spot.d : ["",0,0,0,""]
            readonly property int w: d[3]
            readonly property real tw: label.implicitWidth
            readonly property real th: label.implicitHeight
            property bool named: false
            property int side: 0
            readonly property bool foreign: !!spot&&spot.foreign
            x:spot?spot.x:0; y:spot?spot.y:0; visible:!!spot
            z:hh.hovered?5:w
            onCityIdChanged:{named=false;side=0}
            Rectangle { x:-width/2;y:x;width:it.w===3?9:it.w===2?7:it.w===1?5:4;height:width;radius:width/2;opacity:it.foreign?.6:1
                color:it.w>1&&!it.foreign||hh.hovered?Theme.nightAccent:"#ffffff";border.width:it.w>1?1.5:0;border.color:Theme.night }
            Rectangle { visible:Theme.look==="brut"&&label.visible;opacity:label.opacity;x:label.x-3;y:label.y;width:it.tw+6;height:it.th;color:Theme.night }
            Txt { id:label;x:it.side===0?9:it.side===1?-width-9:-width/2;y:it.side<2?-height/2:it.side===2?-height-4:5;visible:opacity>.02;opacity:hh.hovered?1:it.named?(it.foreign?.62:it.w?1:.88):0
                Behavior on opacity { enabled:Theme.motion&&!c.globe.interacting;NumberAnimation{duration:130} }
                text:it.d[0];elide:Text.ElideNone;color:"#ffffff";font.pixelSize:it.w===3?17:it.w===2?14:12;font.weight:it.w>1&&!it.foreign?600:500;style:Text.Outline;styleColor:Theme.a(Theme.night,.85) }
            Rectangle { visible:hh.hovered&&!!it.d[4];x:5;y:it.side===3?25:13;width:ob.implicitWidth+14;height:22;radius:Theme.r(6);color:Theme.mix(Theme.night,Theme.paper,.08);border.color:Theme.nightEdge
                Txt{id:ob;anchors.centerIn:parent;text:it.d[4];font.pixelSize:12;color:Theme.paper2} }
            Item { x:it.named?Math.min(-8,label.x):-8;y:it.named?Math.min(-8,label.y):-8;width:(it.named?Math.max(8,label.x+it.tw):8)-x;height:(it.named?Math.max(8,label.y+it.th):8)-y
                HoverHandler{id:hh;enabled:!!it.spot;cursorShape:Qt.PointingHandCursor}
                TapHandler{enabled:!!it.spot;onTapped:if(it.spot)c.globe.look(it.d[1],it.d[2],Math.min(c.globe.maxZoom,Math.max(14,c.globe.zoom*1.6)))}
            }
        }
    }
    ListModel { id: cityPool }
    Timer {
        id: populate
        interval: 16; repeat: true
        onTriggered: {
            const wanted=Math.min(c.poolLimit,Math.ceil(c.spots.length/12)*12)
            // Append a small batch per tick; do not reset all existing delegates.
            for(let i=0;i<12 && cityPool.count<wanted;i++)
                cityPool.append({slot:cityPool.count})
            if(cityPool.count>=wanted){stop();if(!sorter.running)sorter.start()}
        }
    }
    onSpotsChanged: if(cityPool.count<spots.length&&!populate.running)populate.start()
}
