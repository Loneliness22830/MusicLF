import QtQuick

// Sculpted, static music-themed dashboard banner. Real program status only.
Card {
    id:hero
    objectName:"clayHero"
    property bool paused:false
    property string subtitle:""
    width:parent?parent.width:0;height:152;radius:Theme.r(18)
    from:"#39596d";to:"#203b52";edge:"#63869a"
    clip:false
    Item {
        id:art
        width:130;height:130;x:14;anchors.verticalCenter:parent.verticalCenter
        Rectangle {
            width:112;height:112;radius:56;anchors.centerIn:parent
            color:"#243e54";border.color:"#7199ad"
            Relief {anchors.fill:parent;tint:"#314f65";lower:"#20384e";round:56;depth:4}
            Repeater {
                model:[96,82,68]
                Rectangle {required property int modelData;anchors.centerIn:parent;width:modelData;height:width;radius:width/2;color:"transparent";border.width:1;border.color:"#587c94";opacity:.65}
            }
            Rectangle {anchors.centerIn:parent;width:54;height:54;radius:27;color:"#71bbc2"
                Relief {anchors.fill:parent;tint:"#79c1c7";lower:"#408593";round:27;depth:2}
                Icon {anchors.centerIn:parent;name:"player";size:30;color:"#f0f8fa";weight:1.9}
            }
            RoundImg {anchors.centerIn:parent;width:70;height:70;radius:35;source:App.info.logo;visible:!!App.info.logo}
        }
        Rectangle {x:95;y:85;width:32;height:32;radius:10;color:"#d4e5e8"
            Relief {anchors.fill:parent;tint:parent.color;round:parent.radius;depth:2}
            Icon {anchors.centerIn:parent;name:"wave";size:19;color:"#356a79";weight:2}
        }
    }
    Column {
        x:art.x+art.width+16;anchors.verticalCenter:parent.verticalCenter;width:parent.width-x-24;spacing:6
        Txt {width:parent.width;text:App.info.name || "Music L.F.";font.family:Theme.head;font.pixelSize:Math.min(28,Math.max(21,hero.width/34));font.weight:700;color:"#f2f7fa"}
        Txt {width:parent.width; text:hero.paused?"Публікація на паузі": "Твій музичний центр керування";color:"#d8e7ef";font.pixelSize:14;font.weight:500}
        Txt {width:parent.width;text:hero.subtitle;color:"#c6dce5";font.pixelSize:12;visible:!!text}
        Btn {text:"Відкрити плеєр";icon:"play";kind:"acc";implicitHeight:36;onClicked:App.go("player")}
    }
}
