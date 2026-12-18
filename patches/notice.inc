            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                SettingDropdown {
                    id: profList
                    objectName: "profileList"
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: 36
                    menuModel: ["Load profile"].concat(bridge.profiles)
                    backgroundColor: AouStyle.black40
                    onMenuClicked: function(index) { baseView.loadProfile(index); currentIndex = 0 }
                }
                CustomText {
                    Layout.fillWidth: true
                    text: bridge.smuState
                    wrapMode: Text.WordWrap
                    color: bridge.ready ? AouStyle.grey : "#f3b968"
                }
                LinuxButton {
                    strCaption: "Use current"
                    visible: bridge.ready
                    bButtonEnabled: !bridge.busy && !bridge.running && bridge.smuOffsets.length > 0
                    onButtonReleased: {
                        bridge.useCurrent()
                        cpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning = 2
                        ocModel.iOCModeSwitchIndex = 1
                    }
                }
                LinuxButton {
                    strCaption: bridge.ready ? "Read CPU" : "Setup"
                    bButtonEnabled: !bridge.busy && !bridge.running
                    onButtonReleased: if (bridge.ready) bridge.readSMU(); else { settingsModel.iSelectedIndex=0;commonModel.handleTabSwitch(3) }
                }
            }
