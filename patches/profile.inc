            CustomSwitchControl {
                visible: ocModel.iOCModeSwitchIndex === 0
                iCompHeight: 48
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                strSelectionColor: AouStyle.orange
                strMode: "System76 power profile"
                listOptionText: ["Battery","Balanced","Performance"]
                listOptionTooltip: ["Favor energy saving","Balance power and speed","Favor performance"]
                listVisibleComponent: [true,true,true]
                iOptionCount: 3
                property int choice: baseView.linuxMode
                Component.onCompleted: vValue = choice
                onChoiceChanged: vValue = choice
                onValueChanged: function(value) { baseView.linuxMode = Number(value) }
                enabled: bridge.modeAvailable
            }
            CustomText {
                visible: ocModel.iOCModeSwitchIndex === 0 && !bridge.modeAvailable
                text: "System76 Power unavailable"
                color: AouStyle.grey
            }
