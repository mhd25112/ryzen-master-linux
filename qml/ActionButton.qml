import QtQuick
import QtQuick.Controls

Button {
    id: control
    property color fill: "#343434"
    property string hint
    implicitHeight: 34
    implicitWidth: Math.max(86, label.implicitWidth + 30)
    opacity: enabled ? 1 : 0.43
    hoverEnabled: true
    ToolTip.text: hint
    ToolTip.delay: 650
    ToolTip.visible: hovered && !!hint
    contentItem: Caption {
        id: label
        horizontalAlignment: Text.AlignHCenter
        text: control.text
        color: "white"
        font.weight: Font.DemiBold
    }
    background: Rectangle {
        radius: 4
        color: control.down ? Qt.darker(control.fill,1.25)
             : control.hovered ? Qt.lighter(control.fill,1.22) : control.fill
        border.color: control.visualFocus ? "white" : "transparent"
    }
}
