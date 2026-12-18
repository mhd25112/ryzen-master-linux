    property bool bShowMainPage: true
    property bool bComponentModified: false
    property int linuxMode: bridge.modeIndex
    property string pendingDescription: ""
    function openStress() {
        if (bridge.running || bridge.busy) return
        stressDialog.stressTestDropDownIndex = commonModel.iSelectedHardware
        stressDialog.stressTestDuration = settingsModel.iStressTestDuration
        stressDialog.open()
    }
    function review(kind) {
        let group = kind === "mode" ? (ocModel.iOCModeSwitchIndex === 1 ? "pbo" : "profile") : kind
        let description = bridge.prepare(group, linuxMode, cpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning)
        if (description !== "") {
            pendingDescription = description
            reviewDialog.open()
        }
    }
    function loadProfile(index) {
        if(index === 0) return
        let modes = bridge.loadProfile(index-1)
        if(modes.length === 3) {
            ocModel.iOCModeSwitchIndex = modes[0]
            cpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning = modes[1]
            linuxMode = modes[2]
        }
    }
    SimpleTextDialog {
        id: reviewDialog
        objectName: "reviewDialog"
        dialogTitle: "Review changes"
        dialogText: baseView.pendingDescription
        dialogWidth: 540
        dialogButtons: ["Apply","Cancel"]
        bIsRightButtonGradient: false
        dialogButtonColor: AouStyle.orange
        onModalDialogButtonClicked: function(i) {
            if(i === 0) bridge.applyPending()
            close()
        }
        onClosed: bridge.clearPending()
        onEscapeKeyPressed: close()
    }
    SimpleTextDialog {
        id: resultDialog
        dialogTitle: "AMD Ryzen Master"
        dialogText: ""
        dialogWidth: 510
        dialogButtons: ["Close"]
        bIsRightButtonGradient: false
        dialogButtonColor: AouStyle.orange
        onModalDialogButtonClicked: close()
        onEnterKeyPressed: close()
        onEscapeKeyPressed: close()
    }
    Connections {
        target: bridge
        function onMessage(msg) {
            resultDialog.dialogText = msg
            resultDialog.open()
        }
    }
    ModalDialog {
        id: saveDialog
        objectName: "saveDialog"
        dialogWidth: 405
        dialogTitle: "Save CPU profile"
        dialogButtons: ["Save","Cancel"]
        bIsRightButtonGradient: false
        dialogButtonColor: AouStyle.orange
        CustomDialogText { text:"Use a unique name for these staged settings." }
        TextField {
            id: profileName
            objectName: "profileName"
            Layout.fillWidth: true
            placeholderText: "Profile name"; placeholderTextColor:"#a8a8a8"
            maximumLength: 40
            color: "white"
            background: Rectangle { color: AouStyle.black40 }
        }
        onOpened: profileName.forceActiveFocus()
        onModalDialogButtonClicked: function(i) {
            close()
            if(i===0) bridge.saveProfile(profileName.text, ocModel.iOCModeSwitchIndex,cpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning,baseView.linuxMode)
        }
        onEscapeKeyPressed: close()
        onEnterKeyPressed: modalDialogButtonClicked(0)
    }
    StressTestPopup {
        id: stressDialog
        objectName: "stressDialog"
        dialogButtonColor: AouStyle.orange
        bIsRightButtonGradient: false
        upButtonIcon: "qrc:/Img/chevron-up-orange.png"
        downButtonIcon: "qrc:/Img/chevron-down-orange.png"
        onModalDialogButtonClicked: function(i) {
            close()
            if (i === 0) {
                settingsModel.iStressTestDuration = Number(stressTestDuration)
                if(bridge.startTest(iStressTestHardwareIndex,Number(stressTestDuration))) {
                    commonModel.iSelectedHardware = iStressTestHardwareIndex
                    commonModel.handleTabSwitch(1)
                }
            }
        }
        onEscapeKeyPressed: close()
        onEnterKeyPressed: modalDialogButtonClicked(0)
    }
    Connections {
        target:memTune
        function onReviewReady(details) {
            ramReview.dialogText=details+"\n\nExperimental BIOS writes can corrupt data or prevent boot. Settings may take effect after a restart or be ignored. CPU rollback does not restore RAM. Save your work before applying."
            ramReview.open()
        }
    }
    SimpleTextDialog {
        id:ramReview
        objectName:"ramReview"
        dialogTitle:"Review RAM changes"
        dialogWidth:565
        dialogButtons:["Apply to firmware","Cancel"]
        dialogButtonColor:AouStyle.orange
        bIsRightButtonGradient:false
        onModalDialogButtonClicked:function(i){
            if (i===0) memTune.action("apply")
            close()
        }
        onClosed:memTune.cancel()
        onEscapeKeyPressed:close()
    }
