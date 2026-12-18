import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: win
    title: "AMD Ryzen Master"
    width: Math.min(1328, Screen.desktopAvailableWidth)
    height: Math.min(800, Screen.desktopAvailableHeight)
    minimumWidth: 1030
    minimumHeight: 625
    visible: true
    color: "#191919"
    flags: Qt.Window | Qt.FramelessWindowHint
    font.family: "Noto Sans"
    font.pixelSize: 14
    palette.window: "#191919"
    palette.windowText: "#eee"
    palette.text: "#eee"
    palette.base: "#2d2d2d"
    palette.button: "#343434"
    palette.buttonText: "#fff"
    palette.highlight: "#bf511c"
    palette.highlightedText: "white"
    property int tab: 0
    property int dashIndex: 1
    property int tuningIndex: 0
    property int settingsIndex: 0
    property int zenIndex: 0
    property bool consent: false
    readonly property bool warningVisible: warning.visible
    readonly property bool idle: !bridge.busy && !bridge.running && !zen.loading
    readonly property int panel: [dashIndex,tuningIndex,settingsIndex,zenIndex][tab]
    readonly property bool isMax: visibility === Window.Maximized
    readonly property var pages: [
        [["System","system"],["CPU","cpu"],["RAM","ram"]],
        [["CPU","cpu"],["RAM","ram"]],
        [["General","settings"],["Results","results"]],
        [["Telemetry","telemetry"],["Memory","ram"],["Stability","stability"],["Profiles","profiles"],
         ["Processor","processor"],["Diagnostics","diagnostics"],["Recordings","recordings"]]
    ]
    function go(i) {
        if (i === 1 && !consent) warning.open()
        else tab = i
    }
    function choose(i) {
        if (tab === 0) dashIndex=i
        if (tab === 1) tuningIndex=i
        if (tab === 2) settingsIndex=i
        if (tab === 3) zenIndex=i
    }
    function results() { settingsIndex=1; tab=2 }
    function maximize() { if (isMax) showNormal(); else showMaximized() }
    onClosing: close => {
        if (bridge.busy || bridge.running || zen.recording) {
            close.accepted = false
            if (!alert.visible) bridge.notify(bridge.busy ? "Wait for the current operation to finish."
                : bridge.running ? "Stop the running test before quitting." : "Stop recording before quitting.")
        }
    }
    Rectangle {
        id: header
        width: parent.width
        height: 51
        color: "#151515"
        Rectangle { width: parent.width; height: 1; anchors.bottom: parent.bottom; color: "#070707" }
        MouseArea {
            anchors.fill: parent
            onDoubleClicked: win.maximize()
            onPressed: mouse => { if (mouse.button === Qt.LeftButton) win.startSystemMove() }
        }
        RowLayout {
            anchors.fill: parent
            spacing: 0
            Image {
                Layout.leftMargin: 11
                source: "icons/app.svg"
                sourceSize: Qt.size(34,34)
            }
            Caption {
                text: win.title
                Layout.leftMargin: 12
                Layout.preferredWidth: win.width > 1130 ? 172 : 140
                color: "white"
                font.pixelSize: 16
                font.weight: Font.DemiBold
            }
            Repeater {
                model: [["Dashboard","dashboard"],["Tuning","tuning"],["Settings","settings"],["ZenSMU","monitor"]]
                AbstractButton {
                    id: nav
                    required property int index
                    required property var modelData
                    readonly property bool selected: win.tab === index
                    objectName: ["dashboardButton","tuningButton","settingsButton","zenButton"][index]
                    Accessible.name: modelData[0]
                    hoverEnabled: true
                    Layout.preferredHeight: header.height
                    Layout.preferredWidth: labelRow.implicitWidth + (win.width > 1130 ? 39 : 21)
                    background: Rectangle {
                        color: nav.hovered ? "#252525" : "transparent"
                        Rectangle {
                            width: parent.width-10; height: 2
                            anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: 2 }
                            color: "#ff691d"
                            visible: nav.selected || nav.visualFocus
                        }
                    }
                    contentItem: Item {
                        Row {
                            id: labelRow
                            anchors.centerIn: parent
                            spacing: 9
                            opacity: nav.selected || nav.hovered ? 1 : 0.64
                            Image { source: "icons/"+nav.modelData[1]+".svg"; sourceSize: Qt.size(19,19); anchors.verticalCenter: parent.verticalCenter }
                            Caption { text: nav.modelData[0]; font.pixelSize: 15; color: "white" }
                        }
                    }
                    onClicked: win.go(index)
                }
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "stressButton"
                text: bridge.running ? "Stop test" : "Stress Test"
                fill: bridge.running ? "#b7373d" : "#303030"
                Layout.rightMargin: 10
                Layout.preferredWidth: 126
                enabled: bridge.running || win.idle
                onClicked: if (bridge.running) bridge.stopTest(); else stressDialog.open()
            }
            Repeater {
                model: ["minimize",win.isMax ? "restore" : "maximize","close"]
                AbstractButton {
                    id: windowAction
                    required property int index
                    required property string modelData
                    hoverEnabled: true
                    Layout.preferredWidth: 45
                    Layout.preferredHeight: 48
                    Accessible.name: modelData
                    background: Rectangle { color: windowAction.hovered ? (windowAction.index===2 ? "#aa312d" : "#353535") : "transparent" }
                    contentItem: Item {
                        Image { anchors.centerIn: parent; source: "icons/"+windowAction.modelData+".svg"; sourceSize: Qt.size(17,17) }
                    }
                    onClicked: { if (index===0) win.showMinimized(); else if (index===1) win.maximize(); else win.close() }
                }
            }
        }
    }

    Rectangle {
        id: rail
        width: 110
        anchors { left: parent.left; top: header.bottom; bottom: footer.top }
        color: "#202020"
        Rectangle { width:1; height: parent.height; anchors.right: parent.right; color:"#303030" }
        Column {
            width: parent.width-1
            topPadding: 6
            Repeater {
                model: win.pages[win.tab]
                AbstractButton {
                    id: link
                    required property int index
                    required property var modelData
                    readonly property bool chosen: win.panel === index
                    objectName: "side"+index
                    Accessible.name: modelData[0]
                    hoverEnabled: true
                    height: 64
                    width: rail.width - 1
                    background: Rectangle {
                        color: link.hovered ? "#303030" : link.chosen ? "#292929" : "transparent"
                        Rectangle { height: parent.height - 16; anchors.verticalCenter: parent.verticalCenter; width: 3; color: "#ff6922"; visible: link.chosen || link.visualFocus }
                    }
                    contentItem: Item {
                        Column {
                            anchors.centerIn: parent
                            spacing: 6
                            opacity: link.chosen || link.hovered ? 1 : 0.65
                            Image { source: "icons/"+link.modelData[1]+".svg"; anchors.horizontalCenter: parent.horizontalCenter; sourceSize: Qt.size(21,21) }
                            Caption { text: link.modelData[0]; color:"white"; anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize:12; font.weight:Font.DemiBold }
                        }
                    }
                    onClicked: win.choose(index)
                }
            }
        }
    }
    StackLayout {
        objectName: "activePage"
        anchors { left: rail.right; top: header.bottom; bottom: footer.top; right: parent.right; leftMargin: 30; rightMargin: 10 }
        currentIndex: win.tab===0 ? 0 : win.tab===1 ? 1+win.tuningIndex : win.tab+1
        Dashboard { section: win.dashIndex }
        CpuPage { id: cpu; onSetup: {win.settingsIndex=0; win.tab=2} }
        RamPage { id: memory }
        SettingsPage { results: win.settingsIndex === 1 }
        ZenPage { page: win.zenIndex; onOpenPage: i => win.zenIndex=i; onShowResults: win.results() }
    }
    Rectangle {
        id: footer
        anchors { bottom: parent.bottom; left: parent.left; right: parent.right }
        height: 48
        color: "#202020"
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 19
            spacing: 16
            Caption { text: bridge.live.util+"% CPU"; color: "#bbb"; visible: win.tab!==1 || win.width>=1240 }
            Caption { text: bridge.live.used+" GiB RAM"; color: "#bbb"; visible: win.tab!==1 || win.width>=1240 }
            Caption {
                Layout.fillWidth: true
                text: bridge.running ? bridge.progress : bridge.status
                color: "#ffb587"
                HoverHandler { id: statusHover }
                ToolTip.text: text
                ToolTip.visible: statusHover.hovered && truncated
            }
            Caption { text: bridge.live.tempText; font.weight: Font.DemiBold }
            Caption { text: bridge.live.peak+" MHz"; font.weight: Font.DemiBold; visible: win.tab!==1 || win.width>1160 }
            RowLayout {
                visible: win.tab===1 && win.tuningIndex===0
                ActionButton { text: "Save profile"; objectName:"saveProfile"; enabled: win.idle; onClicked: cpu.save() }
                ActionButton { text: "Review curve"; enabled: win.idle && bridge.ready && cpu.curve!==0; objectName:"reviewCurve"; onClicked: cpu.review("co") }
                ActionButton {
                    objectName:"reviewMode"
                    text: cpu.mode===1 ? "Review PBO" : "Review profile"
                    fill:"#ec5a14"
                    enabled: win.idle && (cpu.mode===1 ? bridge.ready : bridge.modeAvailable)
                    onClicked: cpu.review(cpu.mode===1 ? "pbo" : "profile")
                }
            }
            RowLayout {
                visible: win.tab===1 && win.tuningIndex===1
                ActionButton { text:"Discard edits"; objectName:"discardRAM"; enabled:win.idle && memTune.changes>0; onClicked:memTune.discard() }
                ActionButton {
                    objectName:"reviewRAM"
                    text: memTune.changes ? "Review RAM ("+memTune.changes+")" : "Review RAM"
                    fill:"#ec5a14"
                    enabled:win.idle && memTune.changes>0
                    onClicked:memTune.action("review")
                }
            }
            ActionButton { text: "Results"; visible: win.tab!==1; onClicked: win.results() }
        }
    }
    Prompt {
        id: warning
        objectName: "tuningWarning"
        dialogTitle: "Before tuning"
        dialogText: "Changing processor or memory settings can cause crashes, data loss, hardware damage or a failed boot. Save your work and check how to reset your motherboard settings before applying changes."
        dialogButtons: ["Continue","Cancel"]
        acceptReturn: true
        onModalDialogButtonClicked: i => { close(); if (i===0) { win.consent=true; win.tab=1 } }
    }
    StressDialog { id: stressDialog }
    Prompt {
        id: alert
        objectName: "alert"
        dialogTitle: win.title
        acceptReturn: true
        onModalDialogButtonClicked: close()
    }
    Connections {
        target: bridge
        function onMessage(msg) { alert.dialogText=msg; alert.open() }
    }
    Repeater {
        model: [Qt.LeftEdge,Qt.RightEdge,Qt.TopEdge,Qt.BottomEdge,
                Qt.LeftEdge|Qt.TopEdge,Qt.LeftEdge|Qt.BottomEdge,Qt.RightEdge|Qt.TopEdge,Qt.RightEdge|Qt.BottomEdge]
        MouseArea {
            required property int modelData
            visible: !win.isMax
            readonly property bool side: !!(modelData & (Qt.LeftEdge|Qt.RightEdge))
            readonly property bool cap: !!(modelData & (Qt.TopEdge|Qt.BottomEdge))
            width: side ? cap ? 7 : 4 : win.width
            height: cap ? side ? 7 : 4 : win.height
            x: modelData & Qt.RightEdge ? win.width-width : 0
            y: modelData & Qt.BottomEdge ? win.height-height : 0
            cursorShape: !side ? Qt.SizeVerCursor : !cap ? Qt.SizeHorCursor :
                (!!(modelData&Qt.LeftEdge)===!!(modelData&Qt.TopEdge)) ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
            onPressed: win.startSystemResize(modelData)
        }
    }
}
