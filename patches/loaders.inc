                property string source: commonModel.iSelectedPage === 4 ? "Settings/ZenPage.qml" :
                    bSettingState ? "Settings/LinuxSettings.qml" :
                    bProfileState && bHardwareSelectedRAM ? "Memory/MemoryTuningPage.qml" :
                    bProfileState ? "CPU/CPUTuningPage.qml" :
                    bHardwareSelectedCPU ? "CPU/CPUMetricsPage.qml" :
                    bHardwareSelectedRAM ? "Memory/MemoryMetricsPage.qml" : "System/SystemMetricsPage.qml"
                Loader {
                    id: linuxPage
                    objectName: "activePage"
                    anchors.fill: parent
                    anchors.leftMargin: AouStyle.iMainPageSTDMargin
                    anchors.bottomMargin: 6
                    source: selectedPageLoader.source
                }
            }
            Rectangle {
                Layout.columnSpan: 2
                Layout.preferredHeight: 44
                Layout.fillWidth: true
                color: AouStyle.black32
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 14
                    spacing: 16
                    CustomText {
                        text: bridge.running ? bridge.progress : (zen.recording ? zen.recLabel : bridge.status || (bridge.live.util + "% CPU      " + bridge.live.used + " GiB RAM"))
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        color: bridge.running ? AouStyle.orange : AouStyle.grey
                    }
                    CustomText { text: bridge.live.tempText + "     " + bridge.live.peak + " MHz"; color: AouStyle.white }
                    LinuxButton {
                        strCaption: "Results"
                        visible: !bProfileState
                        onButtonReleased: { settingsModel.iSelectedIndex=1; commonModel.handleTabSwitch(3) }
                    }
                    LinuxButton {
                        visible:bProfileState && bHardwareSelectedRAM
                        objectName:"discardRAM"
                        strCaption:"Discard edits"
                        bButtonEnabled:!bridge.busy && !bridge.running && memTune.changes > 0
                        onButtonReleased:memTune.discard()
                    }
                    LinuxButton {
                        visible:bProfileState && bHardwareSelectedRAM
                        objectName:"reviewRAM"
                        strCaption:memTune.changes ? "Review RAM ("+memTune.changes+")" : "Review RAM"
                        strBgColor:AouStyle.orange
                        bButtonEnabled:!bridge.busy && !bridge.running && !zen.loading && memTune.changes > 0
                        onButtonReleased:memTune.action("review")
                    }
                    LinuxButton {
                        objectName: "saveCPUProfile"
                        strCaption: "Save profile"
                        visible: bProfileState && bHardwareSelectedCPU
                        onButtonReleased: { profileName.text = ""; saveDialog.open() }
                    }
                    LinuxButton {
                        strCaption: "Review curve"
                        visible: bProfileState && bHardwareSelectedCPU && cpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning !== 0
                        bButtonEnabled: !bridge.running && !bridge.busy
                        onButtonReleased: baseView.review("co")
                    }
                    LinuxButton {
                        strCaption: ocModel.iOCModeSwitchIndex === 1 ? "Review PBO" : "Review profile"
                        visible: bProfileState && bHardwareSelectedCPU
                        strBgColor: AouStyle.orange
                        bButtonEnabled: !bridge.running && !bridge.busy
                        onButtonReleased: baseView.review("mode")
                    }
                }
            }
        }
    }
}
