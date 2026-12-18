import QtQuick
import QtQuick.Layouts
import AouStyle 1.0
CustomButton {
    implicitWidth: Math.max(86, iDesiredWidth)
    implicitHeight: 34
    Layout.preferredWidth: implicitWidth
    Layout.preferredHeight: 34
    strBgColor: AouStyle.black48
    strBgHoverColor: "#525252"
    strFgColor: "white"
    enabled: bButtonEnabled
    opacity: enabled ? 1 : 0.5
    bOnlyTextOnButton: true
    iRadius: 3
}
