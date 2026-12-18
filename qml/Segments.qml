import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Row {
    id: root
    property var choices: []
    property int selected: 0
    signal chosen(int index)
    spacing: 1
    Repeater {
        model: root.choices
        AbstractButton {
            id: option
            required property string modelData
            required property int index
            objectName: root.objectName + index
            Accessible.name: modelData
            hoverEnabled: true
            height: 32
            width: label.implicitWidth+25
            background: Rectangle {
                color: root.selected === option.index ? "#e95914" : option.hovered ? "#373737" : "#171717"
                radius: 3
                border.color: option.visualFocus ? "#fff" : "transparent"
            }
            contentItem: Caption {
                id: label
                horizontalAlignment: Text.AlignHCenter
                text: option.modelData
                color: root.selected === option.index ? "white" : "#bdbdbd"
            }
            onClicked: root.chosen(index)
        }
    }
}
