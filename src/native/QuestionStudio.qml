import QtQuick

// Only the left column scrolls. The preview stays visible and is rendered by the
// exact same generator as a confirmed Telegram publication.
Item {
    id: q
    objectName: "questionStudioPage"
    property bool liveEdits: true
    property var cards: []
    property var stats: null
    property bool statsLoading: false
    property var vals: null
    property var defs: ({})
    property var live: null
    property var got: ({})
    property var job: null
    property string doing: ""
    property string file: ""
    readonly property bool pendingWrites: App.questionBusy
    property var invalid: ({})
    property var result: null
    property int generation: 0
    property int renderedGeneration: -1
    property bool rendering: false
    property bool initialLoading: false
    property string error: ""
    property bool adopting: false
    property bool manualDraft: false
    property bool sampleNext: true
    property string genre: "custom"
    property string randomKey: ""
    property bool confirming: false
    property string confirmationId: ""
    readonly property bool hasInvalid: Object.keys(invalid).length > 0
    readonly property bool pending: generation !== renderedGeneration || rendering || pendingWrites
    readonly property bool current: !!result && !pending && !hasInvalid && !error && !doing && draft.text.trim() === result.text
    readonly property bool imageReady: !!result && (result.format === "text" || (result.format === "gif" ? animation.ready : picture.ready))
    readonly property bool canSend: current && result.send_allowed && imageReady
    readonly property bool compact: height < 690
    readonly property int gutter: width < 1000 ? 18 : 30
    readonly property int gap: width < 1000 ? 14 : 20
    readonly property int available: width - 2*gutter
    readonly property int rightWidth: Math.max(310,Math.min(510,Math.round(available*.43)))

    function isChanged(key) { return !!vals && JSON.stringify(vals[key]) !== JSON.stringify(defs[key]) }
    function customChanged(card) { return false }
    function shown(f) {
        if (!f.show || !vals) return !f.show
        return f.show.split("&").every(p=>{if(p[0]==="!")return !vals[p.slice(1)];if(p.includes("~")){const [a,b]=p.split("~");return b.split(",").includes(String(vals[a]))}if(p.includes("=")){const [a,b]=p.split("=");return String(vals[a])===b}return !!vals[p]})
    }
    function requirement(f) {
        for (const part of f.show.split("&")) if (!shown({show:part})) return part.replace(/^!/,"").split(/[~=]/)[0]
        return ""
    }
    function requirementText(key) {
        for (const card of cards) for(const f of card.fields) if(f.key===key) return "Зміни параметр «"+App.clean(f.label)+"»."
        return "Зміни необхідний параметр."
    }
    function jumpToKey(key) {
        for(let i=0;i<groups.count;i++){
            const group=groups.itemAt(i)
            if(group && group.entry.fields.some(f=>f.key===key)){
                const item=group.reveal(key)
                form.forceLayout()
                left.contentY=Math.max(0,Math.min(item.mapToItem(form,0,0).y-12,form.height-left.height))
                return
            }
        }
    }
    function keep(name,value) { got=Object.assign({},got,{[name]:value}) }
    function takeStats(r) { if(r && r.stats)stats=r.stats }
    function refreshStats() {
        if(statsLoading || !vals || pendingWrites || doing || !App.visualActive)return
        const rev=generation
        statsLoading=true
        App.call("qd",{op:"stats"},r=>{statsLoading=false;if(rev===generation && !pendingWrites && !doing)takeStats(r)})
    }
    function listen() {
        if (initialLoading || pendingWrites) return
        initialLoading=true
        App.call("qd",{op:"state"},r=>{
            initialLoading=false
            if (!r.ok) { error=r.msg || "Не вдалося відкрити конструктор.";return }
            vals=r.values;defs=r.defaults;live=r.extra;cards=r.cards;takeStats(r)
            invalidate()
        })
    }
    function set(key,value) {
        if (!vals || doing) return
        const bad=Object.assign({},invalid)
        if(["q_bg_color","q_text_color","q_accent"].includes(key) && !/^#[\da-fA-F]{6}$/.test(String(value))) {
            bad[key]=true;invalid=bad;invalidate();return
        }
        delete bad[key];invalid=bad
        if(JSON.stringify(vals[key])===JSON.stringify(value)) { if (!hasInvalid && pending) invalidate();return }
        const next=Object.assign({},vals,{[key]:value})
        if(key==="q_target")next.q_channel_auto=false
        vals=next
        if(["q_source","q_custom","q_genres"].includes(key) && !manualDraft)sampleNext=true
        if(key==="q_style")randomKey=""
        App.questionPatch({[key]:value})
        invalidate()
    }
    function reset(keys) {
        if(!vals || doing)return
        for(const k of keys)if(defs[k]!==undefined)set(k,defs[k])
    }
    function invalidate() {
        generation++
        confirming=false
        error=""
        if(App.visualActive && vals && !refreshTimer.running) refreshTimer.start()
    }
    function nextQuestion() {
        sampleNext=true;manualDraft=false;randomKey=""
        invalidate()
    }
    function render() {
        if(!vals || pendingWrites || rendering || doing || hasInvalid || !App.visualActive)return
        if(!sampleNext && (!draft.text.trim() || draft.text.trim().length>500)){
            error="Введи питання від 1 до 500 символів."
            return
        }
        const rev=generation
        const data={op:"preview"}
        if(!sampleNext) { data.text=draft.text.trim(); data.genre=genre }
        if(vals.q_style==="random" && !sampleNext && randomKey)data.style_key=randomKey
        rendering=true
        App.call("qd",data,r=>{
            rendering=false
            if(rev===generation && !pendingWrites)takeStats(r)
            if(rev===generation && !pendingWrites && !doing && !hasInvalid) {
                if(r.ok){
                    result=r;renderedGeneration=rev;genre=r.genre
                    if(vals.q_style==="random")randomKey=r.style_key
                    adopting=true;draft.text=r.text;adopting=false
                    sampleNext=false;error="";expire.restart()
                }else error=r.msg || "Не вдалося створити зображення."
            }else if(App.foreground){
                // Show bounded intermediate rendering while edits continue, but never
                // enable Send until the exact latest settings and text are rendered.
                if(r.ok && result && !sampleNext && r.text===draft.text.trim())result=r
                if(!refreshTimer.running)refreshTimer.start()
            }
        })
    }
    function run(a,data,done) {
        if(doing || pendingWrites || hasInvalid){
            App.toast("Зачекай, поки збережуться зміни.","warn")
            return
        }
        if(a==="q_now" && (!canSend || !data || data.id!==result.id || data.confirmed!==true))return
        doing=a
        invalidate()
        App.call("qd",Object.assign({op:"act",a:a},data||{}),r=>{
            doing=""
            if(r.values)vals=r.values
            takeStats(r)
            if(r.ok && a==="q_now"){result=null;sampleNext=true;manualDraft=false;randomKey=""}
            if(r.ok && done)done(r,q)
            if(!r.ok) error=r.msg || "Дію не виконано."
            // Do not leave a consumed or stale preview enabled after any action.
            refreshTimer.restart()
        })
    }
    function pick(what,kind) {file=what;backend.pickFiles(kind)}
    Connections {
        target:App
        function onQuestionSaved(r) {
            if(!q.vals) {q.listen();return}
            if(r.values)q.vals=r.values
            q.takeStats(r)
            q.invalidate()
            if(!r.ok)q.error=r.msg || "Зміни не збережено."
        }
        function onVisualActiveChanged() {
            if(App.visualActive && q.vals){q.refreshStats();if(q.pending || !expire.running)q.invalidate()}
            else refreshTimer.stop()
        }
    }
    Connections {
        target:backend
        function onFilesPicked(json) {
            const kind=q.file
            q.file=""
            if(kind==="q_bg_load"){
                const files=JSON.parse(json)
                if(files.length)q.run("q_bg_load",{paths:files})
            }
        }
    }
    Component.onCompleted: listen()
    Timer {
        id:refreshTimer
        interval:q.vals && q.vals.q_format==="gif" ? 500 : 260
        onTriggered:q.render()
    }
    Timer { id:expire;interval:840000;onTriggered:q.invalidate() }
    Timer { interval:20000;repeat:true;running:App.visualActive && !!q.vals;onTriggered:q.refreshStats() }

    Head {
        x:q.gutter;y:q.compact?12:18;width:q.available
        title:"Питання дня"
        sub:"Конструктор публікацій · зміни зберігаються автоматично"
    }

    Rectangle {
        id: layout
        x:q.gutter;y:q.compact?84:94;width:q.available;height:Math.max(0,q.height-y-18)
        color:"transparent"
        Card {
            id:statsCard
            objectName:"qLibraryStats"
            width:parent.width-q.rightWidth-q.gap
            height:statsContent.implicitHeight+16
            radius:Theme.r(12)
            Column {
                id:statsContent
                x:10;y:8;width:parent.width-20;spacing:q.compact?4:6
                Row {
                    width:parent.width;spacing:8
                    Repeater {
                        model:[
                            {label:"У БІБЛІОТЕЦІ", value:q.stats?q.stats.total:"—"},
                            {label:"ВИКОРИСТАНО З БАЗИ",value:q.stats?q.stats.used:"—"},
                            {label:"ВИБРАНО",value:q.stats?q.stats.selected:"—"}
                        ]
                        Column {
                            required property var modelData
                            width:(parent.width-16)/3
                            spacing:2
                            Txt {width:parent.width;text: modelData.label;font.pixelSize:10;color:Theme.muted;font.weight:600}
                            Txt {width:parent.width;text:String(modelData.value);font.pixelSize:q.compact?21:26;font.weight:700;color:Theme.text}
                        }
                    }
                }
                Txt {
                    width:parent.width
                    text:q.stats ? (q.stats.random?"Випадковий добір":"Поточне коло")+": "+q.stats.cycle_used+" / "+q.stats.selected+" · "+q.stats.remaining+" залишилось у колі" : "Завантажую статистику…"
                    font.pixelSize:11;color:Theme.text2;wrapMode:Text.Wrap
                }
                Rectangle {
                    width:parent.width;height:4;radius:2;color:Theme.line
                    Rectangle {height:parent.height;radius:2;color:Theme.accent;width:parent.width*(q.stats&&q.stats.selected?Math.min(1,q.stats.cycle_used/q.stats.selected):0)}
                }
                Txt {
                    width:parent.width;text:q.stats?"Із вибраних уже використано: "+q.stats.selected_used+" · Надіслано з оновлення: "+q.stats.sent_since_upgrade:""
                    font.pixelSize:11;color:Theme.muted;wrapMode:Text.Wrap
                }
                Txt {
                    width:parent.width;text:(q.stats?q.stats.genres+" жанрів. ":"")+"Враховано відому історію: попередні завершені кола не зберігались. Прев’ю не рахується."
                    font.pixelSize:10;color:Theme.muted;wrapMode:Text.Wrap;lineHeight:1
                }
            }
        }
        Flickable {
            id:left
            enabled:!q.doing
            objectName:"qSettingsScroll"
            y:statsCard.height+10;width:parent.width-q.rightWidth-q.gap; height:Math.max(0,parent.height-y)
            clip:true;contentHeight:form.height+12;boundsBehavior:Flickable.StopAtBounds
            Column {
                id:form;width:left.width-5;spacing:12
                Txt {width:parent.width;text:"НАЛАШТУВАННЯ";font.pixelSize:12;font.weight:600;color:Theme.muted;font.letterSpacing:1}
                Repeater {
                    id:groups
                    model:q.cards
                    SettingsGroup { required property var modelData; entry:modelData;host:q }
                }
                Column {
                    visible:!q.vals
                    width:parent.width;spacing:12
                    Txt {text:q.error || "Завантажую параметри…";color:Theme.muted;wrapMode:Text.Wrap;width:parent.width}
                    Btn {visible:!!q.error;text:"Повторити";onClicked:q.listen()}
                }
            }
        }
        Card {
            id:preview
            objectName:"qFixedPreview"
            anchors.right:parent.right;width:q.rightWidth;height:parent.height
            clip:true;radius:Theme.r(16)
            Column {
                id:side
                x:14;y:12;width:parent.width-28;height:parent.height-24;spacing:q.compact?6:8
                Row {
                    id:titleRow
                    width:parent.width;height:q.compact?28:32
                    Txt {width:parent.width-badge.width-8;height:parent.height;text:"Попередній перегляд";font.pixelSize:Theme.px(23,17);font.weight:600}
                    Rectangle {
                        id:badge;width:68;height:24;radius:12;anchors.verticalCenter:parent.verticalCenter
                        color:Theme.a(q.current?Theme.accent:Theme.warn,.14)
                        Txt {anchors.centerIn:parent;text:q.current?"LIVE":"ОНОВЛ.";font.pixelSize:11;font.weight:600;color:q.current?Theme.link:Theme.warn}
                    }
                }
                Rectangle {
                    id:display
                    objectName:"qLiveViewport"
                    width:parent.width;height:Math.max(96,side.height-titleRow.height-infoLine.height-captionPane.height-draftLabel.height-draft.height-controls.height-send.height-note.height-side.spacing*8)
                    radius:Theme.r(12);color:Theme.field;clip:true
                    Image {
                        id:picture;objectName:"qPreviewImage";readonly property bool ready:picture.status===Image.Ready
                        anchors.fill:parent;anchors.margins:8;fillMode:Image.PreserveAspectFit
                        source:q.result && q.result.format!=="gif" ? q.result.picture : ""
                        visible:!!source.toString();asynchronous:true;cache:false
                        opacity:q.pending && !!q.result ? .60:1
                    }
                    AnimatedImage {
                        id:animation;objectName:"qPreviewGif";readonly property bool ready:animation.status===Image.Ready
                        anchors.fill:parent;anchors.margins:8;fillMode:Image.PreserveAspectFit
                        source:q.result && q.result.format==="gif" ? q.result.picture : ""
                        visible:!!source.toString();playing:visible && App.foreground;paused:!App.visualActive;cache:false
                        opacity:q.pending && !!q.result ? .60:1
                    }
                    Flickable {
                        visible:!!q.result && q.result.format==="text"
                        anchors.fill:parent;anchors.margins:12;contentHeight:bubble.height;clip:true
                        Rectangle {
                            id:bubble;width:parent.width;height:message.height+22;radius:Theme.r(12);color:Theme.mix(Theme.card,Theme.accent,.09)
                            Txt {id:message;x:12;y:11;width:parent.width-24;text:q.result ? q.result.text : "";font.pixelSize:16;wrapMode:Text.Wrap;elide:Text.ElideNone}
                        }
                    }
                    Column {anchors.centerIn:parent;spacing:8;visible:!q.result
                        Icon {anchors.horizontalCenter:parent.horizontalCenter;name:"questions";size:42;color:Theme.muted}
                        Txt {text:q.error?"Не вдалося створити":"Готую приклад…";color:Theme.muted}
                    }
                    Rectangle {
                        visible:q.pending && !!q.result;anchors {horizontalCenter:parent.horizontalCenter;bottom:parent.bottom;bottomMargin:8}
                        width:Math.min(parent.width-12,previewStatus.implicitWidth+20);height:27;radius:13;color:Theme.pop;border.color:Theme.line
                        Txt {id:previewStatus;anchors.centerIn:parent;text:"Оновлюю вигляд…";font.pixelSize:12;color:Theme.muted}
                    }
                }
                Txt {
                    id:infoLine;width:parent.width;height:q.compact?28:32
                    text:q.result ? (q.result.width ? q.result.width+" × "+q.result.height+" · "+q.result.style : "Текст") + " · "+q.result.target : "Формат і розмір з’являться тут"
                    wrapMode:Text.Wrap;elide:Text.ElideRight;maximumLineCount:2;font.pixelSize:12;color:Theme.muted
                }
                Flickable {
                    id:captionPane;width:parent.width;height:q.result && q.result.caption ? Math.min(q.compact?32:42,captionText.height) : 0
                    visible:height>0;clip:true;contentHeight:captionText.height
                    Txt {id:captionText;width:parent.width;text:q.result && q.result.caption ? "Підпис: "+q.result.caption : "";wrapMode:Text.Wrap;elide:Text.ElideNone;font.pixelSize:12;color:Theme.muted}
                }
                Txt {id:draftLabel;width:parent.width;text:"ТЕКСТ ПРИКЛАДУ";font.pixelSize:11;font.weight:600;color:Theme.muted}
                Area {
                    id:draft;objectName:"qDraftText";enabled:!q.doing;width:parent.width;least:q.compact?60:68;most:q.compact?72:80
                    hint:"Тут можна змінити текст питання"
                    onTextChanged:if(!q.adopting && q.vals){q.manualDraft=true;q.sampleNext=false;q.invalidate()}
                }
                Row {
                    id:controls;width:parent.width;height:q.compact?32:36;spacing:8
                    Btn {objectName:"qPreview";width:(parent.width-8)/2;implicitHeight:controls.height;text:"Інше питання";icon:"refresh";enabled:!!q.vals&&!q.doing;onClicked:q.nextQuestion()}
                    Btn {objectName:"qRerender";width:(parent.width-8)/2;implicitHeight:controls.height;text:"Оновити";icon:"eye";enabled:!!q.vals&&!q.doing;onClicked:q.invalidate()}
                }
                Btn {
                    id:send;objectName:"qSend";width:parent.width;implicitHeight:q.compact?36:40;text:"Надіслати цей варіант";icon:"send";kind:"acc";enabled:q.canSend
                    onClicked:{q.confirmationId=q.result.id;q.confirming=true}
                }
                Txt {
                    id:note;width:parent.width;height:Math.min(q.compact?28:42,implicitHeight)
                    text:q.hasInvalid?"Колір має бути #RRGGBB.":q.error|| (q.result && q.result.target_error ? q.result.target_error:"Прев’ю нічого не публікує.")
                    wrapMode:Text.Wrap;elide:Text.ElideRight;maximumLineCount:3;font.pixelSize:12;color:q.error||q.hasInvalid?Theme.badInk:Theme.muted
                }
            }
        }
    }
    Rectangle {
        anchors.fill:parent;z:50;visible:q.confirming;color:Theme.a(Theme.bg,.85)
        MouseArea {anchors.fill:parent}
        Card {
            anchors.centerIn:parent;width:Math.min(parent.width-48,460);height:confirmCol.height+32
            Column {
                id:confirmCol;x:16;y:16;width:parent.width-32;spacing:12
                Txt {width:parent.width;text:"Підтвердити публікацію?";font.pixelSize:21;font.weight:600}
                Txt {width:parent.width;text:q.result?"Надіслати саме переглянутий варіант: "+q.result.target:"";wrapMode:Text.Wrap;elide:Text.ElideNone;color:Theme.muted}
                Row {spacing:8
                    Btn {objectName:"qConfirmSend";text:"Так, надіслати";kind:"acc";enabled:q.canSend && q.confirmationId===q.result.id;onClicked:{const id=q.confirmationId;q.confirming=false;q.run("q_now",{id:id,confirmed:true})}}
                    Btn {objectName:"qCancelSend";text:"Скасувати";onClicked:q.confirming=false}
                }
            }
        }
    }
}
