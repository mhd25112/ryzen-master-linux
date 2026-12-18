            LinuxButton {
                Layout.preferredHeight: 32
                Layout.preferredWidth: 132
                strCaption: bridge.running ? qsTr("Stop test") : qsTr("Stress Test")
                strBgColor: bridge.running ? AouStyle.ruby : AouStyle.black48
                bButtonEnabled: !bridge.busy
                onButtonReleased: if (loaderComponent.item) {
                    if (bridge.running) bridge.stopTest()
                    else loaderComponent.item.openStress()
                }
            }
