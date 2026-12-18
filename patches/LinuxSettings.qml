import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import AouStyle 1.0
import "../Common/Component"
import "../Common/Window"
Item {
    id: linuxSettings
    property bool results: settingsModel.iSelectedIndex === 1
    CustomFlickableWindow {
        anchors.fill: parent
        contentWidth: parent.width-28
        contentHeight: body.implicitHeight+28
        ColumnLayout {
            id: body
            width: parent.width
            spacing: 10
            CustomPageTitle {
                Layout.topMargin:22
                Layout.fillWidth: true
                primaryTitle: linuxSettings.results ? "Stress Test" : "General"
                secondaryTitle: linuxSettings.results ? "Results" : "3.1.2.5621"
                appModeTextVisible: false
                dropDownVisible: false
            }
            ColumnLayout {
                visible: !linuxSettings.results
                Layout.fillWidth: true
                spacing: 12
                CustomText { text:"Monitoring"; font.pixelSize:18; color:"white" }
                CustomGridLayout {
                    columns: 2
                    Layout.fillWidth: true
                    KeyValueControl { Layout.fillWidth:true; Layout.preferredHeight:48; name:"Processor"; value:bridge.cpu }
                    KeyValueControl { Layout.fillWidth:true; Layout.preferredHeight:48; name:"Motherboard"; value:bridge.board }
                    KeyValueControl { Layout.fillWidth:true; Layout.preferredHeight:48; name:"CPU driver"; value:bridge.live.driver }
                    KeyValueControl { Layout.fillWidth:true; Layout.preferredHeight:48; name:"Stress engine"; value:bridge.engineName }
                }
                CustomText {text:"Curve Optimizer and PBO"; font.pixelSize:18; color:"white"; Layout.topMargin:10}
                CustomText {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: bridge.smuState + "  " + bridge.smuSummary
                    color: AouStyle.grey
                }
                RowLayout {
                    LinuxButton { strCaption: "Refresh detection"; onButtonReleased: bridge.detect() }
                    LinuxButton {strCaption:"Verify controls"; strTooltip:"Check CO and PBO without applying changes."; visible:bridge.ready; bButtonEnabled: !bridge.busy && !bridge.running; onButtonReleased:bridge.verifySMU()}
                    LinuxButton { strCaption: "Guide"; onButtonReleased: bridge.guide() }
                    LinuxButton { strCaption: "Read CPU"; visible: bridge.ready; bButtonEnabled: !bridge.busy && !bridge.running; onButtonReleased: bridge.readSMU() }
                }
                CustomText { text:"Stress Test"; font.pixelSize:18; color:"white"; Layout.topMargin:10 }
                RowLayout {
                    CustomText { text:"Test label"; color:"white" }
                    TextField {
                        id: labelInput
                        Layout.preferredWidth: 255
                        text: bridge.label
                        placeholderText:""; placeholderTextColor:"#a8a8a8"
                        maximumLength: 36
                        color: "white"
                        background: Rectangle {color:AouStyle.black40}
                        onTextEdited: bridge.setLabel(text)
                    }
                    CustomText { text:"CPU range"; color:"white" }
                    SettingDropdown {
                        Layout.preferredWidth: 200
                        Layout.preferredHeight: 34
                        menuModel: bridge.threadChoices
                        currentIndex: bridge.scope
                        onMenuClicked: function(i) {bridge.setScope(i)}
                    }
                }
            }
            ColumnLayout {
                visible: linuxSettings.results
                Layout.fillWidth: true
                RowLayout {
                    Item { Layout.fillWidth:true }
                    LinuxButton {strCaption:"Export CSV"; bButtonEnabled: bridge.history.length > 0; onButtonReleased:bridge.exportCsv()}
                }
                CustomText { visible: !bridge.history.length; text: "No results"; color:"white" }
                Repeater {
                    model: bridge.history
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: modelData.snapshot ? 114 : 85
                        color: AouStyle.black32
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            RowLayout {
                                CustomText { text:modelData.label + "  ·  " + modelData.test + "  ·  " + modelData.scope; color:"white"; Layout.fillWidth:true; elide:Text.ElideRight }
                                CustomText { text:modelData.date; color:AouStyle.grey }
                            }
                            CustomText { text:modelData.result + "   |   " + modelData.seconds + " s requested   |   Peak Tctl " + modelData.temp + " °C   |   Mean peak clock " + modelData.clock + " MHz   |   " + modelData.profile; color:modelData.result === "Completed" ? "#a0e4bd" : "#ffc08a"; elide:Text.ElideRight; Layout.fillWidth:true }
                            CustomText {
                                visible: !!modelData.snapshot
                                text: modelData.snapshot ? "Last read " + modelData.last_cpu_read + "   |   " + modelData.snapshot : ""
                                color: AouStyle.grey
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                        }
                    }
                }
            }
        }
    }
}
