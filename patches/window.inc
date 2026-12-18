    property real dpi: 1
    property point mousePos: hoverTracker.point.position
    HoverHandler { id: hoverTracker; blocking: false }
    property bool isPopupOpen: false
    signal closePopupRequested()
    onClosing: function(ev) {
        if(isPopupOpen) { ev.accepted = false; closePopupRequested() }
        else if (bridge.busy) { ev.accepted = false; bridge.notify("A tuning action is in progress. Wait for the result before closing.") }
    }
    flags: Qt.Window | Qt.FramelessWindowHint
    width: Math.min(1328, Screen.desktopAvailableWidth)
    height: Math.min(800, Screen.desktopAvailableHeight)
    minimumWidth: Math.min(980, Screen.desktopAvailableWidth)
    minimumHeight: Math.min(600, Screen.desktopAvailableHeight)
    Component.onCompleted: loadMetricsPage()
    Shortcut { sequence: "Ctrl+Q"; onActivated: launcherWindow.close() }
    Repeater {
        model: [Qt.LeftEdge, Qt.RightEdge, Qt.BottomEdge, Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge, Qt.LeftEdge | Qt.BottomEdge]
        delegate: MouseArea {
            z: 50
            visible: !g_bIsWindowMaximzied
            width: index > 3 ? 10 : (index < 2 ? 4 : launcherWindow.width)
            height: index > 3 ? 10 : (index < 2 ? launcherWindow.height : 4)
            x: modelData & Qt.RightEdge ? launcherWindow.width - width : 0
            y: modelData & Qt.BottomEdge ? launcherWindow.height - height : 0
            cursorShape: index > 3 ? (index === 4 ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : index < 2 ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: launcherWindow.startSystemResize(modelData)
        }
    }
