                    bShowCollapseBtn: false
                    dropDownVisible: false
                    appModeTextVisible: false
                }
                CustomText { text:memTune.speed; color:AouStyle.yellow; font.pixelSize:18 }
                LinuxButton {
                    strCaption:"Last request"
                    visible: !!memTune.last
                    onButtonReleased: bridge.notify(memTune.last)
                }
                LinuxButton {
                    strCaption:"Verify RAM"
                    bButtonEnabled:itemMemoryTuning.idle && !memTune.changes
                    onButtonReleased:memTune.action("check")
                }
                LinuxButton {
                    objectName:"ramRead"
                    strCaption:"Read RAM"
                    bButtonEnabled:itemMemoryTuning.idle && !memTune.changes
                    onButtonReleased:memTune.action("read")
                }
            }
            CustomText {
                Layout.fillWidth:true
                wrapMode:Text.WordWrap
                visible:!!memTune.status
                color:AouStyle.yellow
                textFormat: Text.PlainText
                text:memTune.status
            }
            CustomText {
                Layout.fillWidth:true
                wrapMode:Text.WordWrap
                visible:!!memTune.details
                color:AouStyle.grey
                text:memTune.details
            }
