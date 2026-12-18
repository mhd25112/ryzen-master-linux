import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Prompt {
    id: dialog
    objectName:"stressDialog"
    dialogTitle:"Stress Test"
    dialogText:"Save your work first. An unstable system can crash. Testing stops at 85 °C Tctl or if the temperature signal is lost."
    dialogButtons:["Run test","Cancel"]
    dialogWidth:530
    readonly property int workload: formItem ? formItem.workload : 1
    form: ColumnLayout {
        readonly property int workload: testType.currentIndex
        readonly property int seconds: duration.value
        spacing: 12
        RowLayout {
            Caption { text:"Workload"; Layout.fillWidth:true }
            Picker { id:testType; menuModel:["CPU + RAM","CPU","RAM"]; currentIndex:1; Layout.preferredWidth: 205 }
        }
        RowLayout {
            Caption { text:"CPU range"; Layout.fillWidth:true }
            Picker { menuModel:bridge.threadChoices; currentIndex:bridge.scope; Layout.preferredWidth:205; onMenuClicked: i => bridge.setScope(i) }
        }
        NumberField { id:duration; label:"Duration"; minimum:1; maximum:600; unit:"s"; localValue:true; value:30 }
    }
    onModalDialogButtonClicked: i => {
        close()
        if (i===0) bridge.startTest(workload,formItem.seconds)
    }
}
