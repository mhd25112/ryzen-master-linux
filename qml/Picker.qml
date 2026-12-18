import QtQuick
import QtQuick.Controls

ComboBox {
    id: picker
    property var menuModel: []
    property color backgroundColor: "#2c2c2c"
    signal menuClicked(int i)
    onActivated: i => menuClicked(i)
    implicitHeight: 36
    implicitWidth: 178
    model: menuModel
    leftPadding: 12
    rightPadding: 32
    hoverEnabled: true
    palette.highlight: "#4b4b4b"
    palette.buttonText: "white"
    palette.highlightedText: "white"
    palette.text: "white"
    palette.base: "#282828"
    palette.window: "#282828"
    background: Rectangle {
        color: picker.backgroundColor
        border.color: picker.visualFocus || picker.popup.visible ? "#ff6922" : picker.hovered ? "#606060" : "#424242"
        radius: 3
    }
    contentItem: Caption { text: picker.displayText }
    indicator: Image {
        source: "icons/chevron.svg"
        sourceSize: Qt.size(16,16)
        x: picker.width - 25
        y: (picker.height-height)/2
        rotation: picker.popup.visible ? 180 : 0
    }
    delegate: ItemDelegate {
        required property int index
        required property var modelData
        width: picker.width
        height: 34
        highlighted: picker.highlightedIndex === index
        contentItem: Caption { text: String(modelData); color: index === picker.currentIndex ? "#ff9259" : "white" }
        background: Rectangle { color: parent.highlighted || parent.hovered ? "#444" : "#282828" }
    }
    popup: Popup {
        y: picker.height+2
        width: picker.width
        padding: 1
        margins: 6
        implicitHeight: Math.min(list.contentHeight+2, 330)
        background: Rectangle { color: "#282828"; border.color: "#505050"; radius: 3 }
        contentItem: ListView {
            id: list
            clip: true
            model: picker.delegateModel
            currentIndex: picker.highlightedIndex
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
        }
    }
}
