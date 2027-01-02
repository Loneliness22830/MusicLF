import QtQuick

// A presentation of the same player, never a second MediaPlayer or a
// different playlist. Only the visible layout owns expensive visual items.
Item {
    id: f
    objectName: "playerFocusView"
    required property var host
    readonly property var dk: host.dk
    readonly property var cur: host.cur
    readonly property string mode: App.playerFocusLayout
    readonly property bool hasLyrics: mode === "lyrics" || mode === "split"
    readonly property bool hasList: mode === "list" || mode === "split"
    readonly property var trackList: songs.item ? songs.item.trackList : null
    readonly property var modes: [
        {k:"lyrics", t:"Текст", icon:"mic"},
        {k:"split", t:"Текст + список", icon:"grid"},
        {k:"cover", t:"Обкладинка", icon:"image"},
        {k:"list", t:"Список", icon:"list"}
    ]
    readonly property real margin: Math.max(20,Math.min(52,width*.035))
    onTrackListChanged: if(trackList) { host.requestCovers(1); showCurrent(false) }
    function showCurrent(center) {
        if(!trackList || !cur) return
        const i=host.view.findIndex(x=>x.u===cur.u)
        if(i>=0)trackList.positionViewAtIndex(i,center ? ListView.Center : ListView.Contain)
    }
    function layout(k) { App.setPlayerFocusLayout(k); forceActiveFocus() }
    function play() { if(dk && dk.track)dk.toggle();else host.play(0) }
    function seekSeconds(delta) {
        if(dk && dk.len>0)dk.seek(Math.max(0,Math.min(.999,(dk.pos+delta)/dk.len)))
    }
    property real lastAudible: App.vol>0?App.vol:.8
    Connections { target:App;function onVolChanged(){if(App.vol>0)f.lastAudible=App.vol} }
    focus: true
    Keys.onSpacePressed: play()
    Keys.onPressed: e => {
        if (e.key === Qt.Key_Right) { if((e.modifiers & Qt.ShiftModifier) && dk)dk.next(false);else seekSeconds(5);e.accepted=true }
        else if (e.key === Qt.Key_Left) { if((e.modifiers & Qt.ShiftModifier) && dk)dk.prev();else seekSeconds(-5);e.accepted=true }
        else if (!(e.modifiers & (Qt.ControlModifier|Qt.AltModifier|Qt.MetaModifier)) && e.key>=Qt.Key_1 && e.key<=Qt.Key_4) { layout(modes[e.key-Qt.Key_1].k);e.accepted=true }
    }

    // Low-cost, theme-aware ambience: a single static gradient. No full-screen
    // blur pass, continuous background effects, duplicate cover scans or timers.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position:0; color:Theme.mix(Theme.bg,Theme.accent,Theme.dark?.13:.09) }
            GradientStop { position:.54; color:Theme.bg }
            GradientStop { position:1; color:Theme.mix(Theme.bg,Theme.accent2,Theme.dark?.09:.045) }
        }
    }
    Rectangle { anchors { top:parent.top; left:parent.left; right:parent.right } height:1; color:Theme.a(Theme.accent,.45) }
    Item {
        id: header
        x:f.margin; y:14; width:f.width-2*f.margin; height:55
        Row {
            anchors.verticalCenter:parent.verticalCenter; spacing:10
            Logo { size:32; anchors.verticalCenter:parent.verticalCenter }
            Column { anchors.verticalCenter:parent.verticalCenter; spacing:2
                Txt { text:"Music L.F."; font.pixelSize:17; font.weight:700; font.family:Theme.head }
                Txt { visible:f.width>=1100; text:"МУЗИЧНИЙ ПРОСТІР"; font.pixelSize:10; font.letterSpacing:1.7; color:Theme.muted }
            }
        }
        Seg {
            objectName: "focusModeSelector"
            anchors.centerIn:parent; cell:38; items:f.modes; value:f.mode
            onPicked: k=>f.layout(k)
        }
        Btn {
            objectName:"focusExitButton"
            anchors {right:parent.right;verticalCenter:parent.verticalCenter}
            icon:"close"; text:f.width>=1060?"Вийти":""
            implicitHeight:38; tip:"Вийти з повноекранного режиму (Esc або F11)"
            onClicked:App.closePlayerFocus()
        }
    }
    Rectangle { x:f.margin;y:header.y+header.height+8;width:parent.width-2*f.margin;height:1;color:Theme.line }

    Item {
        id: content
        x:f.margin; y:header.y+header.height+22
        width:f.width-2*f.margin; height:Math.max(0,transport.y-y-14)
        readonly property real gap:18
        Loader {
            id: words
            objectName:"focusLyricsLoader"
            active:f.hasLyrics
            x:0; y:0
            width:f.mode==="split" ? Math.round((content.width-content.gap)*.53) : content.width
            height:content.height
            sourceComponent: Lyrics {
                objectName:"focusLyrics"
                track:f.cur; dk:f.dk; immersive:true; centerLyrics:f.mode==="lyrics"
                onGrow:f.layout("lyrics"); onHide:f.layout("cover")
            }
        }
        Rectangle {
            visible:f.mode==="split"; x:words.width+content.gap/2;y:12;height:Math.max(0,content.height-24);width:1;color:Theme.line
        }
        Loader {
            id:songs
            objectName:"focusSongsLoader"
            active:f.hasList
            x:f.mode==="split" ? words.width+content.gap : Math.max(0,(content.width-Math.min(1120,content.width))/2)
            width:f.mode==="split" ? content.width-x : Math.min(1120,content.width)
            height:content.height
            sourceComponent: FocusSongs {}
        }
        Loader {
            id: artwork
            objectName:"focusCoverLoader"
            active:f.mode==="cover"
            anchors.fill:parent
            sourceComponent: Item {
                readonly property real artSize: Math.max(100,Math.min(width*.55,height*.64,Math.max(100,height-155),440))
                Column {
                    anchors.centerIn:parent; spacing:14
                    Rectangle {
                        id: bigArt
                        anchors.horizontalCenter:parent.horizontalCenter
                        width:artSize; height:width; radius:Theme.r(24); color:Theme.card; border.color:Theme.line2
                        RoundImg { id:bigCover; anchors.fill:parent; anchors.margins:1; radius:bigArt.radius; source:f.host.activeCover; songTitle:f.cur?f.cur.t:"Music L.F." }
                        Icon { anchors.centerIn:parent; name:"note"; size:Math.min(80,parent.width*.24); color:Theme.faint; visible:!bigCover.ready&&(!Theme.pulse||GraphicsInfo.api===GraphicsInfo.Software) }
                    }
                    Txt { anchors.horizontalCenter:parent.horizontalCenter; width:Math.min(content.width*.85,680); horizontalAlignment:Text.AlignHCenter; text:f.cur?f.cur.t:"Обери пісню"; font.pixelSize:Math.max(24,Math.min(40,content.height*.07)); font.family:Theme.head; font.weight:Theme.hw }
                    Txt { anchors.horizontalCenter:parent.horizontalCenter; width:Math.min(content.width*.85,680); horizontalAlignment:Text.AlignHCenter; text:f.cur?f.cur.a||"Music L.F.":"Перейди до списку, щоб розпочати"; font.pixelSize:16; color:Theme.muted }
                    PulseWave {
                        anchors.horizontalCenter:parent.horizontalCenter
                        width:Math.min(content.width*.8,560); height:Math.max(28,Math.min(70,content.height*.12))
                        ambient:true; visible:!Theme.lite && !!f.cur; reactive:!!f.cur && !!f.dk && f.dk.waveVisible; playing:!!f.dk && f.dk.waveRunning
                    }
                    Btn { visible:!f.cur; anchors.horizontalCenter:parent.horizontalCenter; icon:"list"; text:"Обрати пісню"; kind:"acc"; onClicked:f.layout("list") }
                }
            }
        }
    }

    component FocusSongs: Item {
        id: panel
        property alias trackList: tracks
        property real rowHeight:60
        Item {
            id:listHeader
            width:parent.width; height:84
            Item {
                anchors { left:parent.left;right:parent.right;top:parent.top;leftMargin:10;rightMargin:10 }
                height:32
                Btn { id:goCurrent;anchors {right:parent.right;verticalCenter:parent.verticalCenter}
                    icon:"note";kind:"ghost";enabled:!!f.cur;implicitWidth:34;tip:"До поточної пісні";onClicked:f.showCurrent(true) }
                Txt { id:count;anchors {right:goCurrent.left;rightMargin:7;verticalCenter:parent.verticalCenter}
                    text:App.num(f.host.view.length);font.pixelSize:12;color:Theme.muted }
                Txt { anchors {left:parent.left;right:count.left;rightMargin:7;verticalCenter:parent.verticalCenter}
                    text:"Список пісень";font.pixelSize:22;font.family:Theme.head;font.weight:Theme.hw }
            }
            Row {
                id:listBar
                anchors {left:parent.left;right:parent.right;bottom:parent.bottom;leftMargin:10;rightMargin:10;bottomMargin:9}
                height:34; spacing:6
                Drop {
                    id:sourcePick
                    width:Math.min(130,panel.width*.29)
                    items:[{k:"queue",t:"Черга"},{k:"music",t:"Папка"},{k:"done",t:"Опубліковані"},{k:"all",t:"Усі пісні"},{k:"cut",t:"Для монтажу"}]
                    value:f.host.src; onPicked:k=>{f.host.src=k;f.forceActiveFocus()}
                }
                Field {
                    width:Math.max(50,listBar.width-sourcePick.width-32-32-34-4*listBar.spacing)
                    icon:"search";hint:"Знайти пісню";text:f.host.find
                    onEdited:t=>f.host.find=t; onAccepted:f.forceActiveFocus()
                }
                Drop { icon:"filter"; plain:true; value:f.host.flt; items:[{k:"all",t:"Усі"},{k:"no8d",t:"Без 8D"},{k:"8d",t:"Лише 8D"}]; tip:"Фільтр пісень"; onPicked:k=>{f.host.flt=k;f.forceActiveFocus()} }
                Drop { icon:"sort"; plain:true; value:f.host.sort; items:f.host.sorts; tip:"Порядок пісень"; onPicked:k=>{f.host.sort=k;f.forceActiveFocus()} }
                Btn { icon:"refresh"; kind:"ghost"; implicitWidth:34; tip:"Оновити список"; onClicked:f.host.load() }
            }
        }
        ListView {
            id:tracks
            objectName:"focusTrackList"
            x:6; y:listHeader.height; width:parent.width-12; height:Math.max(0,parent.height-y)
            model:f.hasList && App.playerFocus ? f.host.view : []; clip:true; boundsBehavior:Flickable.StopAtBounds
            cacheBuffer:60
            onContentYChanged:f.host.requestCovers(100)
            onHeightChanged:f.host.requestCovers(100)
            delegate: Rectangle {
                id:r
                required property var modelData
                required property int index
                readonly property bool on:!!f.cur && f.cur.u===modelData.u
                width:Math.max(0,tracks.width-8);height:60;radius:Theme.r(10)
                color:on?Theme.a(Theme.accent,Theme.dark?.18:.13):hover.hovered?Theme.a(Theme.text,.055):"transparent"
                border.color:on?Theme.a(Theme.accent,.40):"transparent"
                HoverHandler { id:hover; cursorShape:Qt.PointingHandCursor }
                TapHandler { onTapped:{f.host.play(r.index);f.forceActiveFocus()} }
                Item {
                    x:7; width:28;height:parent.height
                    Txt { anchors.centerIn:parent;visible:!r.on&&!hover.hovered; text:r.index+1; font.pixelSize:12;color:Theme.muted }
                    Icon { anchors.centerIn:parent;visible:r.on||hover.hovered;name:r.on&&f.dk&&f.dk.activePlay?"pause":"play";size:17;color:r.on?Theme.link:Theme.text }
                }
                Rectangle {
                    x:40; y:7; width:46;height:46;radius:Theme.r(8);color:Theme.card2
                    RoundImg { id:art; anchors.fill:parent; radius:parent.radius; source:f.host.coverFor(r.modelData); songTitle:r.modelData.t||"" }
                    Icon { anchors.centerIn:parent;visible:!art.ready&&(!Theme.pulse||GraphicsInfo.api===GraphicsInfo.Software);name:"note";size:18;color:Theme.faint }
                }
                Column {
                    x:97;anchors.verticalCenter:parent.verticalCenter;width:Math.max(0,parent.width-x-58);spacing:2
                    Txt { width:parent.width;text:r.modelData.t||"";font.pixelSize:15;font.weight:600;color:r.on?Theme.link:Theme.text }
                    Txt { width:parent.width;text:r.modelData.a||r.modelData.s||"";font.pixelSize:12;color:Theme.muted }
                }
                Txt { anchors { right:parent.right;rightMargin:12;verticalCenter:parent.verticalCenter } width:40;horizontalAlignment:Text.AlignRight;text:r.modelData.d?App.dur(r.modelData.d):"";font.pixelSize:12;color:Theme.muted }
            }
        }
        Bar { view:tracks;visible:tracks.visibleArea.heightRatio<.999 }
        Spin { visible:!f.host.loaded;anchors.centerIn:tracks }
        Txt { visible:f.host.loaded&&!f.host.view.length;anchors.centerIn:tracks;text:f.host.items.length?"Нічого не знайдено":"Список пісень порожній";color:Theme.muted }
    }

    // Permanent player controls: the same deck, output, volume, shuffle and
    // repeat preferences remain active in every view and in the regular player.
    Rectangle {
        id:transport
        objectName:"focusTransport"
        x:0; width:parent.width; height:118; anchors.bottom:parent.bottom
        color:Theme.mix(Theme.bg,Theme.card,.62)
        Rectangle { anchors {top:parent.top;left:parent.left;right:parent.right} height:1;color:Theme.line2 }
        Item {
            id:transportTop
            anchors {left:parent.left;right:parent.right;top:parent.top;leftMargin:f.margin;rightMargin:f.margin;topMargin:8}
            height:64
            readonly property real sideWidth:Math.max(0,(width-controls.width)/2-12)
            Item {
                anchors {left:parent.left;verticalCenter:parent.verticalCenter}
                width:transportTop.sideWidth;height:64
                Rectangle {
                    anchors.verticalCenter:parent.verticalCenter;width:58;height:58;radius:Theme.r(9);color:Theme.box
                    RoundImg { id:smallArt; anchors.fill:parent; radius:parent.radius;source:f.host.activeCover;songTitle:f.cur?f.cur.t:"" }
                    Icon { anchors.centerIn:parent;visible:!smallArt.ready&&(!Theme.pulse||GraphicsInfo.api===GraphicsInfo.Software);name:"note";size:22;color:Theme.faint }
                }
                Column {
                    x:70;width:Math.max(0,parent.width-75);anchors.verticalCenter:parent.verticalCenter;spacing:3
                    Txt { width:parent.width;text:f.cur?f.cur.t:"Нічого не грає";font.pixelSize:16;font.weight:700 }
                    Txt { width:parent.width;text:f.cur?f.cur.a||f.cur.s||"": "Обери пісню зі списку";font.pixelSize:12;color:Theme.muted }
                }
            }
            Row {
                id:controls
                anchors.centerIn:parent;spacing:8
                Btn { icon:"shuffle";kind:f.dk&&f.dk.shuffle?"acc":"ghost";implicitWidth:38;implicitHeight:38;enabled:!!f.dk;tip:"Навмання";onClicked:f.dk.setShuffle(!f.dk.shuffle) }
                Btn { icon:"prev";kind:"ghost";implicitWidth:40;implicitHeight:44;enabled:!!f.cur;tip:"Попередня";onClicked:f.dk.prev() }
                Rectangle {
                    id:mainPlay
                    objectName:"focusPlay"
                    width:58;height:58;radius:29;color:playHover.hovered?Qt.lighter(Theme.accent,1.13):Theme.accent
                    border.color:Theme.a(Theme.text,.2)
                    Icon { anchors.centerIn:parent;name:f.dk&&f.dk.activePlay?"pause":"play";size:27;color:Theme.on }
                    HoverHandler { id:playHover;cursorShape:Qt.PointingHandCursor }
                    TapHandler { onTapped:{f.play();f.forceActiveFocus()} }
                    Accessible.role:Accessible.Button;Accessible.name:f.dk&&f.dk.activePlay?"Пауза":"Відтворити"
                    activeFocusOnTab:true;Keys.onSpacePressed:f.play();Keys.onReturnPressed:f.play()
                }
                Btn { icon:"next";kind:"ghost";implicitWidth:40;implicitHeight:44;enabled:!!f.cur;tip:"Наступна";onClicked:f.dk.next(false) }
                Btn { icon:"repeat";kind:f.dk&&f.dk.repeat>0?"acc":"ghost";text:f.dk&&f.dk.repeat===2?"1":"";implicitWidth:42;implicitHeight:38;enabled:!!f.dk;tip:["Без повтору","Повтор списку","Повтор пісні"][f.dk?f.dk.repeat:0];onClicked:f.dk.setRepeat((f.dk.repeat+1)%3) }
            }
            Item {
                anchors {right:parent.right;verticalCenter:parent.verticalCenter}
                width:transportTop.sideWidth;height:64
                Row {
                    anchors {right:parent.right;verticalCenter:parent.verticalCenter} spacing:7
                    Btn { icon:App.vol>0?"volume":"mute";kind:"ghost";implicitWidth:32;tip:"Увімкнути / вимкнути звук";onClicked:App.setVol(App.vol>0?0:f.lastAudible) }
                    Slide { width:Math.max(60,Math.min(115,parent.parent.width-90));anchors.verticalCenter:parent.verticalCenter;value:App.vol;onMoved:v=>App.vol=v;onDone:v=>App.setVol(v) }
                    Drop {
                        objectName:"focusAudioOutput"
                        icon:"headphones";plain:true;menuWidth:380;items:App.audioRoute.rows;value:App.audioPreference
                        tip:"Аудіовихід: "+App.audioRoute.name;onPicked:k=>{App.setAudioOutput(k);f.forceActiveFocus()}
                    }
                }
            }
        }
        Row {
            id:seekRow
            anchors {left:parent.left;right:parent.right;bottom:parent.bottom;leftMargin:f.margin;rightMargin:f.margin;bottomMargin:14}
            height:21; spacing:12
            Txt { width:47;height:parent.height;text:f.dk&&f.dk.preparing?"…":App.dur(f.dk?f.dk.pos:0);color:Theme.muted;horizontalAlignment:Text.AlignRight;font.pixelSize:13 }
            Slide { objectName:"focusSeek"; width:Math.max(20,seekRow.width-94-2*seekRow.spacing);anchors.verticalCenter:parent.verticalCenter;value:f.dk&&f.dk.len?f.dk.pos/f.dk.len:0;onDone:v=>{if(f.dk)f.dk.seek(v)} }
            Txt { width:47;height:parent.height;text:App.dur(f.dk?f.dk.len:0);color:Theme.muted;font.pixelSize:13 }
        }
    }
    Connections { target:f.dk;function onTrackChanged(){f.showCurrent(false)} }
}
