            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 12
                CustomText {
                    Layout.fillWidth: true
                    text: bridge.smuSummary
                    color: AouStyle.grey
                    wrapMode: Text.WordWrap
                }
                LinuxButton {
                    visible: bridge.ready
                    strCaption: "Review rollback"
                    bButtonEnabled: !bridge.running && !bridge.busy
                    onButtonReleased: baseView.review("rollback")
                }
            }
            RowLayout {
                visible: bridge.igpuAvailable
                Layout.fillWidth: true
                Layout.topMargin: 10
                spacing: 16
                CustomSpinBox {
                    objectName: "gpuCurve"
                    id: gpuCurve
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48
                    name: "Integrated Radeon curve   ·   Current " + bridge.igpuValue
                    value: bridge.igpuValue
                    from: -25
                    to: 30
                    stepSize: 1
                    enableEditing: true
                    themeColor: AouStyle.orange
                    backgroundColor: AouStyle.black32
                }
                LinuxButton {
                    objectName: "gpuReview"
                    strCaption: "Review iGPU"
                    bButtonEnabled: !bridge.busy && !bridge.running && gpuCurve.value !== bridge.igpuValue
                    onButtonReleased: { bridge.stageGpu(gpuCurve.value); baseView.review("igpu") }
                }
            }
            Item { Layout.preferredHeight: 18 }
