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
