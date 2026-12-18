import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

ScrollPane {
    id: root
    property int mode: 1
    property int curve: 0
    property int power: bridge.modeIndex
    readonly property bool idle: !bridge.busy && !bridge.running && !zen.loading
    signal setup()
    function save() { saveBox.open() }
    function review(kind) {
        const text = bridge.prepare(kind,power,curve)
        if (text) { reviewBox.dialogText = text; reviewBox.open() }
    }
    function load(i) {
        if (i <= 0) return
        const data = bridge.loadProfile(i-1)
        if (data.length===3) { mode=data[0]; curve=data[1]; power=data[2] }
    }
    contentHeight: body.implicitHeight+24
    ColumnLayout {
        id: body
        width: root.contentWidth
        spacing: 12
        RowLayout {
            Layout.topMargin: 21
            spacing: 14
            Caption { text: "CPU"; font.pixelSize: 25; font.weight: Font.DemiBold }
            Caption { text: bridge.cpu; font.pixelSize: 18; color: "#adadad"; Layout.fillWidth: true }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Picker {
                objectName: "profileList"
                Layout.preferredWidth: 220
                menuModel: ["Load profile"].concat(bridge.profiles)
                enabled: root.idle
                onMenuClicked: i => { root.load(i); currentIndex=0 }
            }
            Caption {
                text: bridge.smuState
                Layout.fillWidth: true
                color: bridge.ready ? "#b2b2b2" : "#f4b475"
                wrapMode: Text.WordWrap
            }
            ActionButton {
                objectName: "useCurrent"
                text: "Use current"
                visible: bridge.ready
                enabled: root.idle && bridge.smuOffsets.length > 0
                onClicked: { bridge.useCurrent(); root.mode=1; root.curve=2 }
            }
            ActionButton {
                text: bridge.ready ? "Read CPU" : "Setup"
                enabled: root.idle
                onClicked: if (bridge.ready) bridge.readSMU(); else root.setup()
            }
        }
        Rectangle {
            color: "#222"
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            Layout.topMargin: 4
            RowLayout {
                anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter
                spacing: 22
                Caption { text: "Control Mode"; font.weight: Font.DemiBold }
                Segments {
                    objectName: "controlMode"
                    choices: ["Power profile","PBO limits"]
                    selected: root.mode
                    onChosen: i => root.mode=i
                }
            }
        }
        GridLayout {
            visible: root.mode===1
            Layout.fillWidth: true
            columns: 2
            rowSpacing: 3
            columnSpacing: 5
            Repeater {
                model: bridge.limits
                NumberField {
                    required property var modelData
                    required property int index
                    objectName: "pbo"+index
                    label: modelData.label
                    maximum: modelData.maximum
                    unit: modelData.unit
                    hint: modelData.hint
                    enabled: modelData.supported && !bridge.busy
                    value: modelData.staged
                    onEdited: n => modelData.staged=n
                }
            }
        }
        RowLayout {
            visible: root.mode===0
            spacing: 18
            Caption { text: bridge.modeAvailable ? "System76 Power" : "System76 Power unavailable" }
            Segments {
                choices: ["Battery","Balanced","Performance"]
                selected: root.power
                enabled: bridge.modeAvailable
                opacity: enabled ? 1 : 0.5
                onChosen: i => root.power=i
            }
        }
        RowLayout {
            Layout.topMargin: 6
            Caption { text: "Curve Optimizer"; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Segments {
                objectName: "curveMode"
                choices: ["Keep current","All cores","Per core"]
                selected: root.curve
                onChosen: i => root.curve=i
            }
        }
        GridLayout {
            Layout.fillWidth: true
            visible: root.curve!==0
            columns: 2
            columnSpacing: 5
            rowSpacing: 3
            Repeater {
                model: root.curve===2 ? bridge.offsets : bridge.allOffsets
                NumberField {
                    required property var modelData
                    required property int index
                    objectName: "curve"+index
                    label: modelData.label
                    minimum: -35
                    maximum: 30
                    enabled: !bridge.busy
                    value: modelData.staged
                    onEdited: n => modelData.staged=n
                }
            }
            Item { Layout.fillWidth: true; Layout.preferredWidth:1; visible: root.curve===1 }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: bridge.ready
            Caption { Layout.fillWidth: true; text: bridge.smuSummary; color:"#adadad"; wrapMode: Text.WordWrap }
            ActionButton { text:"Review rollback"; enabled:root.idle; onClicked: root.review("rollback") }
        }
        RowLayout {
            visible: bridge.igpuAvailable
            Layout.fillWidth: true
            NumberField {
                id: gpu
                objectName:"gpuCurve"
                label: "Integrated Radeon curve   ·   "+bridge.igpuValue
                minimum: -25
                maximum: 30
                localValue: true
                value: bridge.igpuValue
                enabled: !bridge.busy
                readonly property int readback: bridge.igpuValue
                onReadbackChanged: value=readback
            }
            ActionButton {
                objectName: "gpuReview"
                text: "Review iGPU"
                enabled: root.idle && gpu.value!==bridge.igpuValue
                onClicked: { bridge.stageGpu(gpu.value); root.review("igpu") }
            }
        }
    }
    Prompt {
        id: reviewBox
        objectName: "reviewDialog"
        dialogTitle: "Review changes"
        dialogButtons: ["Apply","Cancel"]
        dialogWidth: 570
        onModalDialogButtonClicked: i => { if (i===0) bridge.applyPending(); close() }
        onClosed: bridge.clearPending()
    }
    Prompt {
        id: saveBox
        objectName: "saveDialog"
        dialogTitle: "Save CPU profile"
        dialogButtons: ["Save","Cancel"]
        dialogWidth: 425
        acceptReturn: false
        form: TextField {
            objectName: "profileName"
            placeholderText: "Profile name"
            maximumLength: 40
            color: "#fff"
            placeholderTextColor:"#aaa"
            background: Rectangle { color:"#343434"; radius: 4; border.color:"#666" }
            onAccepted: saveBox.modalDialogButtonClicked(0)
        }
        onOpened: { formItem.text=""; formItem.forceActiveFocus() }
        onModalDialogButtonClicked: i => {
            close()
            if (i===0) bridge.saveProfile(formItem.text, root.mode,root.curve,root.power)
        }
    }
}
