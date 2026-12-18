import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollPane {
    id: root
    required property bool results
    readonly property bool idle: !bridge.busy && !bridge.running && !zen.loading
    contentHeight: body.implicitHeight+24
    onResultsChanged: contentY=0
    ColumnLayout {
        id:body
        width:root.contentWidth
        spacing:15
        RowLayout {
            Layout.fillWidth:true
            Layout.topMargin:20
            spacing:15
            Caption { text: root.results ? "Stress Test" : "General"; font.pixelSize:25; font.weight:Font.DemiBold }
            Caption { text:root.results ? "Results" : bridge.version; font.pixelSize:18; color:"#aaa"; Layout.fillWidth:true }
            ActionButton { text:"Export CSV"; visible:root.results; enabled:bridge.history.length>0; onClicked:bridge.exportCsv() }
            ActionButton { text:"Guide"; visible:!root.results; onClicked:bridge.guide() }
        }
        ColumnLayout {
            visible:!root.results
            Layout.fillWidth:true
            spacing:14
            Caption { text:"Monitoring"; font.pixelSize:18; font.weight:Font.DemiBold }
            ValueGrid { entries:[["Processor",bridge.cpu],["Motherboard",bridge.board],["CPU driver",bridge.live.driver],["Stress engine",bridge.engineName]] }
            Caption { text:"Curve Optimizer and PBO"; font.pixelSize:18; font.weight:Font.DemiBold; Layout.topMargin:9 }
            Caption { Layout.fillWidth:true; wrapMode:Text.WordWrap; text:bridge.smuState+"  "+bridge.smuSummary; color:"#b9b9b9" }
            RowLayout {
                spacing:10
                ActionButton { text:"Refresh detection"; enabled:root.idle; onClicked:bridge.detect() }
                ActionButton { text:"Verify controls"; visible:bridge.ready; enabled:root.idle; onClicked:bridge.verifySMU() }
                ActionButton { text:"Read CPU"; visible:bridge.ready; enabled:root.idle; onClicked:bridge.readSMU() }
            }
            Caption { text:"Stress Test"; font.pixelSize:18; font.weight:Font.DemiBold; Layout.topMargin:9 }
            RowLayout {
                spacing:15
                Caption { text:"Test label" }
                TextField {
                    text:bridge.label; maximumLength:36
                    Layout.preferredWidth:244
                    Layout.preferredHeight:36
                    background:Rectangle { color:"#2e2e2e"; radius:3; border.color:"#454545" }
                    onTextEdited:bridge.setLabel(text)
                }
                Caption { text:"CPU range"; Layout.leftMargin:12 }
                Picker { menuModel:bridge.threadChoices; currentIndex:bridge.scope; onMenuClicked:i => bridge.setScope(i) }
            }
        }
        ColumnLayout {
            visible:root.results
            Layout.fillWidth:true
            Caption { text:"No results"; visible: !bridge.history.length; color:"#bbb" }
            Repeater {
                model:bridge.history
                Rectangle {
                    required property var modelData
                    Layout.fillWidth:true
                    Layout.preferredHeight:modelData.snapshot ? 111 : 84
                    color:"#222"; radius:4
                    ColumnLayout {
                        anchors.fill:parent
                        anchors.margins:13
                        RowLayout {
                            Caption { text:modelData.label+"   ·   "+(modelData.engine || "Legacy")+"   ·   "+modelData.test+"   ·   "+modelData.scope; Layout.fillWidth:true }
                            Caption { text:modelData.date; color:"#bbb" }
                        }
                        Caption {
                            Layout.fillWidth:true
                            text:modelData.result+"   |   "+modelData.seconds+" s requested   |   Peak Tctl "+modelData.temp+" °C   |   Mean peak clock "+modelData.clock+" MHz   |   "+modelData.profile
                            color:modelData.result==="Completed" ? "#9cdab4" : "#fac08e"
                        }
                        Caption { visible:!!modelData.snapshot; Layout.fillWidth:true; text:modelData.snapshot || ""; color:"#aaa" }
                    }
                }
            }
        }
    }
}
