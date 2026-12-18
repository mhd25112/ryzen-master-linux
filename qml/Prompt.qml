import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: popup
    property string dialogTitle
    property string dialogText
    property int dialogWidth: 520
    property var dialogButtons: ["Close"]
    property Component form
    readonly property alias formItem: extra.item
    property bool acceptReturn: false
    signal modalDialogButtonClicked(int i)
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    padding: 24
    width: Math.min(dialogWidth, parent.width-48)
    closePolicy: Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: "#a8000000" }
    background: Rectangle { color: "#252525"; radius: 7; border.color: "#494949" }
    contentItem: ColumnLayout {
        spacing: 18
        focus: true
        Keys.onReturnPressed: event => {
            if (popup.acceptReturn) popup.modalDialogButtonClicked(0)
            event.accepted = popup.acceptReturn
        }
        Caption { text: popup.dialogTitle; font.pixelSize: 21; font.weight: Font.DemiBold; Layout.fillWidth: true }
        ScrollPane {
            id: description
            visible: !!popup.dialogText
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(info.implicitHeight, popup.parent.height*0.5)
            contentHeight: info.implicitHeight
            Caption {
                id: info
                text: popup.dialogText
                width: description.contentWidth
                wrapMode: Text.Wrap
                elide: Text.ElideNone
                lineHeight: 1.23
                color: "#dedede"
            }
        }
        Loader { id: extra; sourceComponent: popup.form; active: !!popup.form; visible: active; Layout.fillWidth: true }
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Item { Layout.fillWidth: true }
            Repeater {
                model: popup.dialogButtons
                ActionButton {
                    required property int index
                    required property string modelData
                    text: modelData
                    objectName: popup.objectName + "Action" + index
                    fill: index === 0 ? "#ec5a14" : "#414141"
                    onClicked: popup.modalDialogButtonClicked(index)
                }
            }
        }
    }
    onOpened: description.contentY = 0
}
