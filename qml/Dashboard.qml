import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollPane {
    id: root
    required property int section
    property int filterIndex: 0
    readonly property var live: bridge.live
    readonly property var memory: [
        ["Usable",live.total+" GiB"],["Available",live.avail+" GiB"],
        ["In use",live.used+" GiB"],["DIMM temperature",live.ramtemp != null ? live.ramtemp.toFixed(1)+" °C" : "—"]]
    contentHeight: body.implicitHeight + 24
    onSectionChanged: contentY=0
    component Heading: Caption {
        Layout.topMargin: 5
        font.pixelSize:18
        font.weight:Font.DemiBold
    }
    ColumnLayout {
        id: body
        width: root.contentWidth
        spacing: 12
        RowLayout {
            Layout.topMargin: 21
            spacing: 14
            Caption { text:["System","CPU","RAM"][root.section]; font.weight:Font.DemiBold; font.pixelSize:25 }
            Caption {
                text: [bridge.board,bridge.cpu,root.live.total+" GiB usable"][root.section]
                Layout.fillWidth:true
                font.pixelSize:18
                color:"#aaa"
            }
        }
        GridLayout {
            visible: root.section!==2
            Layout.fillWidth: true
            columns: 4
            rowSpacing: 6
            columnSpacing: 6
            Repeater {
                model: bridge.gauges
                Rectangle {
                    id: gauge
                    required property var modelData
                    Layout.preferredHeight: 78
                    Layout.preferredWidth: 1
                    Layout.fillWidth:true
                    color: hover.hovered ? "#2c2c2c" : "#232323"
                    radius: 4
                    HoverHandler { id: hover }
                    ToolTip.text: modelData.hint
                    ToolTip.visible: hover.hovered
                    ToolTip.delay: 650
                    RowLayout {
                        anchors.fill:parent
                        anchors.leftMargin:17
                        anchors.rightMargin:14
                        spacing: 16
                        Canvas {
                            id: dial
                            width:42
                            height:42
                            property real ratio: Math.min(1,Math.max(0,gauge.modelData.amount / gauge.modelData.maximum))
                            onRatioChanged: requestPaint()
                            onPaint: {
                                const ctx=getContext("2d")
                                ctx.clearRect(0,0,width,height)
                                ctx.lineWidth=4; ctx.lineCap="round"
                                const angle=Math.PI*0.75
                                const sweep=Math.PI*1.5
                                ctx.beginPath()
                                ctx.arc(21,22,17,angle,angle+sweep)
                                ctx.strokeStyle="#494949"; ctx.stroke()
                                if (ratio>0) {
                                    ctx.beginPath()
                                    ctx.arc(21,22,17,angle,angle+sweep*ratio)
                                    ctx.strokeStyle=gauge.modelData.accent; ctx.stroke()
                                }
                            }
                        }
                        ColumnLayout {
                            spacing:3
                            Layout.fillWidth:true
                            Caption { text:modelData.label; color:"#bdbdbd"; Layout.fillWidth:true }
                            Row {
                                spacing:6
                                Caption {
                                    text:modelData.amount>=0 ? Number(modelData.amount).toFixed(modelData.decimals).replace(/\.0$/,"") : "—"
                                    font.pixelSize:23; font.weight:Font.DemiBold
                                }
                                Caption { text:modelData.unit; anchors.bottom:parent.bottom; anchors.bottomMargin:3; color:"#c6c6c6" }
                            }
                        }
                    }
                }
            }
        }
        Heading { visible: root.section===0; text: bridge.cpu }
        ValueGrid {
            visible:root.section===0
            entries:[["CPU driver",root.live.driver],["CPU boost",root.live.boost],["Power profile",root.live.power],["Energy preference",root.live.epp]]
        }
        Heading { visible:root.section!==1; text:"Memory" }
        ValueGrid { visible:root.section!==1; entries:root.memory }
        Rectangle {
            visible: root.section===2
            Layout.fillWidth:true
            Layout.preferredHeight:83
            color:"#222"; radius:3
            ColumnLayout {
                anchors.fill:parent
                anchors.margins:16
                RowLayout {
                    Caption { Layout.fillWidth:true; text:"Memory in use" }
                    Caption { text:root.live.mem+"%"; font.pixelSize:17; font.weight:Font.DemiBold }
                }
                Rectangle { Layout.fillWidth:true; height:7; color:"#404040"; radius:4
                    Rectangle { width:parent.width*root.live.mem/100; height:parent.height; radius:4; color:"#8fc4d1" }
                }
            }
        }
        RowLayout {
            visible: root.section===1
            Layout.topMargin: 4
            Heading { text:"Cores"; Layout.fillWidth:true }
            Segments {
                choices:["All","Preferred","Active"]
                selected:root.filterIndex
                onChosen: i => root.filterIndex=i
            }
        }
        GridLayout {
            visible: root.section===1
            Layout.fillWidth:true
            columns:4
            rowSpacing:6
            columnSpacing:6
            Repeater {
                model:bridge.cores
                Rectangle {
                    id: core
                    required property var modelData
                    readonly property int i: modelData.number
                    readonly property real load:root.live.load[i]
                    readonly property int preference:modelData.preference
                    visible: root.filterIndex===0 || (root.filterIndex===1 ? preference===1 || preference===2 : load>=1)
                    Layout.fillWidth:true
                    Layout.preferredWidth:1
                    Layout.preferredHeight:82
                    color:"#222"; radius:4
                    HoverHandler { id: coreHover }
                    ToolTip.visible: coreHover.hovered
                    ToolTip.delay:600
                    ToolTip.text:"CCD "+modelData.ccd+"   ·   Linux CPUs "+modelData.threads+"   ·   CPPC "+modelData.rank
                    ColumnLayout {
                        anchors.fill:parent
                        anchors.margins:12
                        spacing:3
                        RowLayout {
                            Caption { text:"Core "+core.i; font.weight:Font.DemiBold }
                            Caption { visible: core.preference===1 || core.preference===2; text:"★"; color:core.preference===1 ? "#ffc94f" : "#b9c7ce" }
                            Item { Layout.fillWidth:true }
                            Caption { text:core.load.toFixed(1)+"%"; color:"#ccc" }
                        }
                        RowLayout {
                            Caption { text:root.live.clock[core.i]+" MHz"; Layout.fillWidth:true; color:"#cdcdcd" }
                            Caption { visible:bridge.smuOffsets.length>core.i; text:"CO  "+(bridge.smuOffsets[core.i]??""); color:"#aaa" }
                        }
                        Rectangle {
                            Layout.fillWidth:true; height:4; radius:2; color:"#3c3c3c"
                            Rectangle { height:parent.height; width:parent.width*core.load/100; radius:2; color:"#ff742f" }
                        }
                    }
                }
            }
        }
        Heading { visible:root.section===1; text:"Tuning" }
        ValueGrid {
            visible:root.section===1
            entries:[["Energy preference",root.live.epp],["CPU boost",root.live.boost],["Frequency limit",root.live.cap+" MHz"],["Power profile",root.live.power]]
        }
    }
}
