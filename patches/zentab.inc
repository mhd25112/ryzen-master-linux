            NavigationIconButton {
                id: zenButton
                objectName: "zenButton"
                width: implicitWidth + 24
                height: titleBar.height
                displayText: "ZenSMU"
                fontSize: 14
                iconSource: "qrc:/Img/monitor-icon.png"
                iconSize: 21
                backgroundColor: AouStyle.transparentColor
                highlight: commonModel.iSelectedPage === 4
                accessibleName: "ZenSMU"
                textElideMode: Text.ElideNone
                onClicked: commonModel.handleTabSwitch(4)
            }
