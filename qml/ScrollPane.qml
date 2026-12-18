import QtQuick
import QtQuick.Controls

Flickable {
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    contentWidth: width - 18
    ScrollBar.vertical: ScrollBar {
        policy: parent.contentHeight > parent.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
        contentItem: Rectangle { implicitWidth: 5; color: parent.pressed ? "#bbb" : "#676767"; radius: 3 }
    }
}
