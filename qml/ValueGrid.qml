import QtQuick
import QtQuick.Layouts

GridLayout {
    id: grid
    property var entries: []
    Layout.fillWidth: true
    columns: 2
    rowSpacing:3
    columnSpacing:5
    Repeater {
        model: grid.entries
        Rectangle {
            required property var modelData
            Layout.fillWidth:true
            Layout.preferredWidth:1
            Layout.preferredHeight:46
            color:"#222"
            radius:3
            RowLayout {
                anchors.fill:parent
                anchors.leftMargin:17
                anchors.rightMargin:17
                Caption { text:modelData[0]; color:"#bbb"; Layout.fillWidth:true }
                Caption { text:modelData[1]; font.weight:Font.Medium }
            }
        }
    }
}
