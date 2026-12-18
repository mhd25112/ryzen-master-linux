import QtQuick
import QtQuick.Layouts

ScrollPane {
    id: root
    readonly property bool idle: !bridge.busy && !bridge.running && !zen.loading
    property bool pendingRead: false
    function readIfReady() {
        if (visible && pendingRead && !memTune.changes && idle && bridge.ready) {
            pendingRead=false
            memTune.action("read")
        }
    }
    onVisibleChanged: if (visible) { pendingRead=true; readIfReady() }
    onIdleChanged: if (idle) readIfReady()
    contentHeight: body.implicitHeight+26
    ColumnLayout {
        id: body
        width: root.contentWidth
        spacing: 9
        RowLayout {
            Layout.fillWidth:true
            Layout.topMargin: 20
            spacing: 13
            Caption { text:"RAM"; font.pixelSize:25; font.weight: Font.DemiBold }
            Caption { text:bridge.live.total+" GiB usable"; color:"#aaa"; font.pixelSize:18; Layout.fillWidth:true }
            Caption { text:memTune.speed; color:"#ffcc49"; font.pixelSize:18; font.weight:Font.DemiBold }
            ActionButton { text:"Last request"; visible: !!memTune.last; onClicked:bridge.notify(memTune.last) }
            ActionButton { text:"Verify RAM"; enabled:bridge.ready && root.idle && !memTune.changes; onClicked:memTune.action("check") }
            ActionButton { objectName:"ramRead"; text:"Read RAM"; enabled:bridge.ready && root.idle && !memTune.changes; onClicked:memTune.action("read") }
        }
        Caption {
            Layout.fillWidth:true
            visible:!!text
            wrapMode:Text.WordWrap
            text: bridge.ready ? memTune.status : bridge.smuState
            color:"#ffbd61"
        }
        Caption { text:memTune.details; visible:!!text; color:"#b0b0b0"; Layout.fillWidth:true }
        Repeater {
            model:memTune.groups
            ColumnLayout {
                id: group
                required property var modelData
                Layout.fillWidth:true
                Layout.topMargin: 9
                spacing: 10
                Caption { text:group.modelData.title; font.pixelSize:18; font.weight:Font.DemiBold }
                GridLayout {
                    Layout.fillWidth:true
                    columns:2
                    columnSpacing:5
                    rowSpacing:3
                    Repeater {
                        model:group.modelData.items
                        NumberField {
                            required property var modelData
                            objectName: "ram"+modelData.ident
                            label: modelData.label
                            value: modelData.staged
                            previous: value!==modelData.current ? String(modelData.current)+"   →" : ""
                            localValue:true
                            accent:"#ffcd46"
                            minimum:modelData.minimum
                            maximum:modelData.maximum
                            step:modelData.step
                            unit:modelData.unit
                            hint:modelData.hint
                            choices:modelData.choices
                            enabled:root.idle
                            onEdited: n => memTune.edit(modelData.ident,n)
                        }
                    }
                    Item { Layout.fillWidth:true; Layout.preferredWidth:1; visible: group.modelData.items.length%2===1 }
                }
            }
        }
    }
    Connections {
        target:memTune
        function onReviewReady(details) {
            review.dialogText=details+"\n\nExperimental firmware writes can corrupt data or prevent boot. Changes may take effect after a restart or be ignored. CPU rollback cannot restore RAM settings."
            review.open()
        }
    }
    Prompt {
        id:review
        objectName:"ramReview"
        dialogTitle:"Review RAM changes"
        dialogWidth:590
        dialogButtons:["Apply to firmware","Cancel"]
        onModalDialogButtonClicked: i => { if (i===0) memTune.action("apply"); close() }
        onClosed:memTune.cancel()
    }
}
