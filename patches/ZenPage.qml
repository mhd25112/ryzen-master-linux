import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import AouStyle 1.0
import "../Common/Component"
import "../Common/Window"
import "../Common/Dialogs"

Item {
    id: root
    objectName: "zenPage"
    readonly property int page: settingsModel.zenIndex
    readonly property bool idle: !bridge.running && !bridge.busy && !zen.loading
    readonly property var titles: ["Live telemetry", "Memory timings", "Stability tests", "Tuning profiles", "Processor", "Diagnostics", "Compare recordings"]
    readonly property var traces: zen.history
    readonly property var sample: traces.length ? traces[traces.length-1] : ({})
    readonly property var metrics: [
        ["Package power", "PPT", "ppt_value_w", "ppt_limit_w", "W"],
        ["Sustained current", "TDC", "tdc_value_a", "tdc_limit_a", "A"],
        ["Peak current", "EDC", "edc_value_a", "edc_limit_a", "A"],
        ["Temperature", "Tctl", "tctl_value_c", "tctl_limit_c", "°C"]]
    property int selected: 0
    readonly property var metric: metrics[selected]
    readonly property var points: traces.filter(t => typeof t[metric[2]] === "number")
    readonly property var readings: points.map(t => t[metric[2]])
    readonly property real avg: readings.length ? readings.reduce((a,b)=>a+b,0)/readings.length : 0
    readonly property real peak: readings.length ? Math.max(...readings) : 0
    readonly property var mem: zen.memory
    readonly property var health: zen.health
    readonly property var result: zen.lastTest
    readonly property var profile: zen.comparison
    property string selectedFile: ""
    property string firstLog: ""
    property string secondLog: ""
    readonly property string log1: zen.recordings[logA.currentIndex] || ""
    readonly property string log2: logB.currentIndex ? zen.recordings[logB.currentIndex-1] || "" : ""
    readonly property color muted: "#b3b3b3"
    readonly property color orange: AouStyle.orange
    readonly property color surface: AouStyle.black32
    readonly property color raised: AouStyle.black40
    readonly property color good: "#98d8b0"

    function refreshPage() {
        if (!root.idle) return
        if (page === 1) zen.request("memory","")
        if (page === 3) zen.request("list","")
        if (page === 4 || page === 5) zen.request("health","")
        if (page === 6) zen.request("logs","")
    }
    property bool needsRead: false
    onIdleChanged: if (idle && needsRead) reload.restart()
    onPageChanged: { flick.contentY=0; reload.restart() }
    Component.onCompleted: reload.restart()
    Timer {
        id: reload
        interval: 60
        onTriggered: {
            root.needsRead = !root.idle
            if (!root.needsRead) root.refreshPage()
            chart.requestPaint()
        }
    }
    Connections {
        target: zen
        function onSampleChanged() { if (root.page === 0) chart.requestPaint() }
        function onChanged() {
            if (root.profile.name) root.selectedFile=root.profile.name
            if (zen.stats.names && !zen.loading) {
                root.firstLog=zen.stats.names[0]
                root.secondLog=zen.stats.names[1]||""
            }
        }
    }
    onSelectedChanged: chart.requestPaint()

    component LabelText: Text {
        textFormat: Text.PlainText
        font.family: "Noto Sans"
        font.pixelSize: 14
        color: "white"
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    component Hint: LabelText {
        Layout.fillWidth: true
        color: root.muted
        wrapMode: Text.WordWrap
        elide: Text.ElideNone
    }
    component Heading: LabelText {
        font.pixelSize: 17
        font.weight: Font.DemiBold
        Layout.topMargin: 3
    }
    component Choice: SettingDropdown {
        Layout.preferredWidth: 155
        Layout.preferredHeight: 35
        backgroundColor: AouStyle.black48
        currentIndex: 0
        opacity: enabled ? 1 : 0.55
        onMenuClicked: function(i){currentIndex=i}
    }
    component Readings: GridLayout {
        id: group
        property var entries: []
        columns: 4
        rowSpacing: 2
        columnSpacing: 2
        Layout.fillWidth: true
        Repeater {
            model: group.entries
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: 41
                color: root.surface
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    LabelText { text: modelData.key; color: root.muted; Layout.fillWidth: true }
                    LabelText { text: modelData.value; font.weight: Font.Medium }
                }
            }
        }
    }
    component DataRow: Rectangle {
        id: row
        property string title
        property var entries: []
        property bool header: false
        property bool alternate: false
        property bool marked: false
        Layout.fillWidth: true
        Layout.preferredHeight: header ? 37 : 35
        color: header ? "#343434" : alternate ? "#242424" : root.surface
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 8
            LabelText {
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                text: row.title
                color: row.header ? root.muted : "white"
                font.weight: row.header ? Font.Normal : Font.Medium
            }
            Repeater {
                model: row.entries
                delegate: LabelText {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    text: String(modelData)
                    color: row.header ? root.muted : row.marked ? "#ffb47e" : "white"
                    horizontalAlignment: Text.AlignRight
                }
            }
        }
    }
    CustomFlickableWindow {
        id: flick
        anchors.fill: parent
        contentWidth: parent.width-28
        contentHeight: body.implicitHeight+24
        ColumnLayout {
            id: body
            width: parent.width
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 22
                spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    LabelText { Layout.fillWidth:true; text: root.titles[root.page]; font.pixelSize: 25; font.weight: Font.DemiBold }
                }
                Rectangle { visible: root.page === 0 && !!zen.sampleTime; width: 7; height: 7; radius: 4; color: root.good }
                LabelText {
                    visible: root.page === 0
                    text: zen.sampleTime ? zen.sampleTime : "Waiting for telemetry"
                    color: root.muted
                }
                LinuxButton {
                    visible: (root.page !== 0 && root.page !== 2) || (root.page === 0 && !zen.sampleTime)
                    strCaption: root.page === 0 ? "Read CPU" : "Refresh"
                    bButtonEnabled: root.idle
                    onButtonReleased: root.page === 0 ? bridge.readSMU() : root.refreshPage()
                }
            }
            Hint {
                visible: !!zen.message && (root.page === 1 || root.page >= 3)
                text: zen.message
                color: "#ffc090"
            }

            ColumnLayout {
                visible: root.page === 0
                Layout.fillWidth: true
                spacing: 10
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: root.metrics
                        delegate: Rectangle {
                            id: tile
                            required property var modelData
                            required property int index
                            readonly property var v: root.sample[modelData[2]]
                            readonly property var cap: root.sample[modelData[3]]
                            readonly property bool chosen: index === root.selected
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.preferredHeight: 93
                            color: chosen || hit.containsMouse ? root.raised : root.surface
                            border.color: chosen ? root.orange : "transparent"
                            radius: 3
                            activeFocusOnTab: true
                            Keys.onSpacePressed: root.selected = index
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData[0]
                            Accessible.onPressAction: root.selected=index
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 14
                                spacing: 4
                                RowLayout {
                                    LabelText { text: modelData[0]; Layout.fillWidth:true; color: root.muted }
                                    LabelText { text: modelData[1]; color: tile.chosen ? root.orange : root.muted; font.weight: Font.DemiBold }
                                }
                                RowLayout {
                                    LabelText { text: tile.v === undefined ? "—" : tile.v.toFixed(1); font.pixelSize: 23; font.weight: Font.DemiBold }
                                    LabelText { text: (tile.cap ? " / " + Math.round(tile.cap) : "") + " " + modelData[4]; color: root.muted }
                                }
                                Rectangle {
                                    Layout.fillWidth: true
                                    height: 3
                                    color: "#444444"
                                    Rectangle {
                                        height: parent.height
                                        width: tile.cap ? Math.max(0,Math.min(1,tile.v/tile.cap))*parent.width : 0
                                        color: tile.chosen ? root.orange : "#b1b1b1"
                                    }
                                }
                            }
                            MouseArea {
                                id: hit
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.selected=index
                            }
                        }
                    }
                }
                Rectangle {
                    color: root.surface
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(167,Math.min(260,flick.height-440))
                    RowLayout {
                        id: chartTitle
                        anchors { left:parent.left; right:parent.right; top:parent.top; margins:16 }
                        spacing: 20
                        LabelText { text: root.metric[0] + "  ·  " + root.metric[4]; font.weight:Font.DemiBold; Layout.fillWidth: true }
                        LabelText { text: root.points.length ? "Mean   "+root.avg.toFixed(1)+" "+root.metric[4] : ""; color:root.muted }
                        LabelText { text: root.points.length ? "Peak   "+root.peak.toFixed(1)+" "+root.metric[4] : ""; color:root.orange }
                    }
                    Canvas {
                        id: chart
                        anchors { left:parent.left; right:parent.right; top:chartTitle.bottom; bottom:parent.bottom; margins:12 }
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.clearRect(0,0,width,height)
                            const data=root.points, field=root.metric[2]
                            if(!data.length || width<100 || height<44) return
                            const top=10, left=43, bottom=height-24, right=width-17
                            const span=bottom-top, range=right-left
                            const max=Math.max(root.peak,root.sample[root.metric[3]]||1)
                            const newest=data[data.length-1].epoch
                            const seconds=Math.max(10,Math.min(120,Math.ceil((newest-data[0].epoch)/10)*10))
                            ctx.font='12px "Noto Sans"'
                            ctx.textAlign="right"
                            ctx.lineWidth=1
                            ctx.fillStyle="#b1b1b1"
                            ctx.strokeStyle="#393939"
                            for(let i=0;i<=4;++i) {
                                let y=top+span*i/4
                                ctx.fillText(String(Math.round(max*(4-i)/4)),left-10,y+4)
                                ctx.beginPath(); ctx.moveTo(left,y); ctx.lineTo(right,y); ctx.stroke()
                            }
                            ctx.textAlign="center"
                            for(let i=0;i<=5;++i)
                                ctx.fillText(i===5?"Now":"−"+Math.round((5-i)*seconds/5)+" s",left+i*range/5,height-4)
                            const x = p => right-(newest-p.epoch)*range/seconds
                            const y = p => bottom-span*Math.max(0,p[field])/max
                            ctx.beginPath()
                            ctx.moveTo(x(data[0]),y(data[0]))
                            for(let i=1;i<data.length;++i) ctx.lineTo(x(data[i]),y(data[i]))
                            ctx.strokeStyle=root.orange
                            ctx.lineWidth=2
                            ctx.stroke()
                            ctx.lineTo(right,bottom); ctx.lineTo(x(data[0]),bottom); ctx.closePath()
                            const fill=ctx.createLinearGradient(0,top,0,bottom)
                            fill.addColorStop(0,"rgba(255,105,33,0.36)")
                            fill.addColorStop(1,"rgba(255,105,33,0.01)")
                            ctx.fillStyle=fill
                            ctx.fill()
                            ctx.beginPath(); ctx.arc(right,y(data[data.length-1]),3.5,0,Math.PI*2)
                            ctx.fillStyle=root.orange; ctx.fill()
                        }
                    }
                    LabelText { anchors.centerIn: parent; visible: !root.points.length; text: bridge.smuState; color: root.muted }
                }
                Readings { entries: zen.rails }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 5
                    spacing: 12
                    Heading { text: "Recorder" }
                    LabelText { Layout.fillWidth: true; text: zen.recLabel; color: zen.recording ? root.orange : root.muted }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 9
                    Choice { id: format; menuModel: ["CSV","JSONL","Phoronix XML"]; enabled: !zen.recording }
                    Choice { id: interval; menuModel: ["250 ms","500 ms","1 second","2 seconds"]; currentIndex:2; enabled: !zen.recording }
                    Choice { id: duration; menuModel: ["10 seconds","1 minute","5 minutes","15 minutes","1 hour"]; currentIndex:1; enabled: !zen.recording }
                    Item { Layout.fillWidth:true }
                    LinuxButton { strCaption: "Recordings"; onButtonReleased: settingsModel.zenIndex=6 }
                    LinuxButton {
                        objectName: "zenRecord"
                        bButtonEnabled: zen.recording || (bridge.ready && !!zen.sampleTime)
                        strCaption: zen.recording ? "Stop recording" : "Start recording"
                        strBgColor: zen.recording ? AouStyle.ruby : root.orange
                        onButtonReleased: {
                            if (zen.recording) zen.stopRecord()
                            else zen.record(format.currentIndex,[10,60,300,900,3600][duration.currentIndex],[250,500,1000,2000][interval.currentIndex])
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                visible: root.page === 1 && !!root.mem.channels
                spacing: 12
                Readings { entries: root.mem.measured || [] }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 18
                    ColumnLayout {
                        Layout.alignment: Qt.AlignTop
                        Layout.fillWidth: true
                        Layout.preferredWidth: 7
                        spacing: 1
                        Heading {
                            text: (root.mem.dram || "Memory") + "   ·   MCLK to UCLK  " + (root.mem.ratio || "—")
                            Layout.bottomMargin: 10
                        }
                        DataRow { title:"Timing"; entries:root.mem.channels||[]; header:true }
                        Hint { visible: !root.mem.rows?.length; text: "No memory controller data available." }
                        Repeater {
                            model: root.mem.rows || []
                            delegate: DataRow {
                                required property var modelData
                                required property int index
                                title: modelData.label
                                entries: modelData.cells
                                alternate: index%2
                                marked: modelData.differs
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.alignment: Qt.AlignTop
                        Layout.fillWidth: true
                        Layout.preferredWidth: 5
                        spacing: 10
                        Heading { text:"Module information" }
                        Repeater {
                            model:root.mem.modules||[]
                            delegate: Rectangle {
                                id: moduleBox
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: moduleInfo.implicitHeight+32
                                color: root.surface
                                ColumnLayout {
                                    id: moduleInfo
                                    anchors { left:parent.left; right:parent.right; top:parent.top; margins:16 }
                                    spacing: 10
                                    RowLayout {
                                        LabelText { text:"SPD  ·  "+moduleBox.modelData.slot; Layout.fillWidth:true; color:root.muted }
                                        LabelText { text:moduleBox.modelData.temp; color:root.orange }
                                    }
                                    Hint { text:moduleBox.modelData.part; color:"white"; font.pixelSize:16; font.weight:Font.DemiBold }
                                    LabelText { text:moduleBox.modelData.size+"   ·   "+root.mem.dram }
                                    Rectangle { Layout.fillWidth:true; height:1; color:"#444444" }
                                    Repeater {
                                        model:moduleBox.modelData.profiles
                                        delegate: Hint { required property var modelData; text:modelData; color:"white" }
                                    }
                                    Hint {
                                        visible:moduleBox.modelData.ignored>0
                                        text: moduleBox.modelData.reason
                                        color:"#ffb47e"
                                    }
                                }
                            }
                        }
                        Hint { text:bridge.live.total+" GiB usable   ·   "+(root.mem.modules?.length||0)+" SPD detected" }
                    }
                }
            }

            ColumnLayout {
                id: bench
                Layout.fillWidth:true
                visible: root.page === 2
                property bool ram: workload.currentIndex === 6
                property int seconds: [1,5,10,30,60,120,300][lengthBox.currentIndex]
                property int scope: ram ? [1,2,4,8,16][threads.currentIndex] : coreChoice.currentIndex
                property int passes: ram ? 1 : passBox.currentIndex+1
                property int percent: ram ? [0,10,20,30,50][footprint.currentIndex] : 0
                property string allocation: percent ? percent+"% of available RAM" : (scope*(scope<=2 ? 128 : 32))+" MiB"
                property int total: seconds * passes * (ram || scope ? 1 : 8)
                property string summary: workload.menuModel[workload.currentIndex] + "   ·   " +
                    (ram ? scope + (scope===1 ? " thread" : " threads") + "   ·   " + allocation : coreChoice.menuModel[scope]+"   ·   "+passes+" pass"+(passes===1?"":"es"))+
                    "   ·   " + total + " s total"
                spacing: 15
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: plan.implicitHeight + 36
                    color:root.surface
                    ColumnLayout {
                        id: plan
                        anchors { left:parent.left; right:parent.right; top:parent.top; margins:18 }
                        spacing:16
                        RowLayout {
                            Layout.fillWidth:true
                            enabled: !bridge.running
                            spacing:14
                            ColumnLayout {
                                Hint { text:"Workload" }
                                Choice { id:workload; Layout.fillWidth:true; menuModel:["Mixed","Integer","Floating point","Cache","Memory per core","Transient","DRAM verification"] }
                            }
                            ColumnLayout {
                                Hint { text:bench.ram ? "Worker threads" : "Physical cores" }
                                Choice { id:coreChoice; visible:!bench.ram; Layout.fillWidth:true; menuModel:["All cores","Core 0","Core 1","Core 2","Core 3","Core 4","Core 5","Core 6","Core 7"] }
                                Choice { id:threads; visible:bench.ram; Layout.fillWidth:true; menuModel:["1 thread","2 threads","4 threads","8 threads","16 threads"] }
                            }
                            ColumnLayout {
                                Hint { text:bench.ram ? "Duration" : "Time per core" }
                                Choice { id:lengthBox; Layout.fillWidth:true; menuModel:["1 second","5 seconds","10 seconds","30 seconds","1 minute","2 minutes","5 minutes"]; currentIndex:2 }
                            }
                            ColumnLayout {
                                visible: !bench.ram
                                Hint { text:"Passes" }
                                Choice { id:passBox; Layout.fillWidth:true; menuModel:["1","2","3","4","5"] }
                            }
                            ColumnLayout {
                                visible: bench.ram
                                Hint { text:"Available RAM" }
                                Choice { id:footprint; Layout.fillWidth:true; menuModel:["Automatic","10%","20%","30%","50%"] }
                            }
                        }
                        Rectangle { Layout.fillWidth:true; height:1; color:"#393939" }
                        RowLayout {
                            Hint { text:bridge.running ? bridge.progress : bench.summary; color:"white"; font.weight:Font.Medium }
                            LinuxButton {
                                objectName:"reviewBench"
                                strCaption:bridge.running ? "Stop test" : "Review test"
                                strBgColor:bridge.running ? AouStyle.ruby : root.orange
                                bButtonEnabled:bridge.running || (root.idle && bridge.ready && bench.total<=3600)
                                onButtonReleased: { if (bridge.running) bridge.stopTest(); else confirmBench.open() }
                            }
                        }
                    }
                }
                Hint { visible:bench.total>3600; text:"Maximum test duration is one hour."; color:"#ffb47e" }
                RowLayout {
                    Heading { text:"Last test" }
                    Item { Layout.fillWidth:true }
                    LinuxButton { strCaption:"Test reports"; onButtonReleased: zen.folder("tests") }
                    LinuxButton { strCaption:"All results"; onButtonReleased:{ settingsModel.iSelectedIndex=1; commonModel.handleTabSwitch(3) } }
                }
                Hint { visible: !root.result.result; text:"No results" }
                ColumnLayout {
                    visible: !!root.result.result
                    Layout.fillWidth:true
                    spacing:1
                    Hint {
                        Layout.bottomMargin:8
                        text: root.result.result ? root.result.name+"   ·   "+root.result.result+"   ·   "+root.result.date : ""
                        color:root.result.result==="Completed" ? root.good : "#ffb47e"
                    }
                    DataRow { header:true; title:"Selection"; entries:["Status","Peak Tctl","Peak power","Clock / rate","MCEs"] }
                    Repeater {
                        model:root.result.details||[]
                        delegate: DataRow {
                            required property var modelData
                            required property int index
                            title:modelData.name
                            entries:[modelData.state,modelData.temp,modelData.power,modelData.speed,modelData.errors]
                            marked:modelData.state!=="passed"
                            alternate:index%2
                        }
                    }
                    Hint { Layout.topMargin:8; text:root.result.error||""; visible:!!root.result.error; color:"#ffb47e" }
                    Hint { Layout.topMargin:8; visible:root.result.log===false; text:"Kernel log inaccessible. MCE coverage is limited." }
                }
            }
            ColumnLayout {
                visible: root.page===3
                Layout.fillWidth:true
                spacing:14
                RowLayout {
                    Layout.fillWidth:true
                    spacing:10
                    LinuxButton {
                        objectName:"captureProfile"
                        strCaption:"Save live profile"
                        strBgColor:root.orange
                        bButtonEnabled:root.idle && bridge.ready
                        onButtonReleased:zen.request("capture","")
                    }
                    LinuxButton { strCaption:"Import TOML"; bButtonEnabled:root.idle; onButtonReleased:importFile.open() }
                    LinuxButton { strCaption: "Profiles folder"; onButtonReleased: zen.folder("profiles") }
                    Item { Layout.fillWidth:true }

                }
                RowLayout {
                    visible:zen.profileFiles.length>0
                    Layout.fillWidth:true
                    spacing:12
                    Choice {
                        id: profilePicker
                        Layout.fillWidth:true
                        menuModel:zen.profileFiles.length ? zen.profileFiles : ["No profiles"]
                        currentIndex:Math.max(0,zen.profileFiles.indexOf(root.selectedFile))
                        onMenuClicked:function(i){root.selectedFile=zen.profileFiles[i]}
                    }
                    LinuxButton {
                        strCaption:"Compare to CPU"
                        bButtonEnabled:root.idle && bridge.ready && zen.profileFiles.length>0
                        onButtonReleased:zen.request("diff",zen.profileFiles[profilePicker.currentIndex])
                    }
                }
                ColumnLayout {
                    Layout.fillWidth:true
                    visible:!!root.profile.name && root.profile.name===zen.profileFiles[profilePicker.currentIndex]
                    spacing:1
                    RowLayout {
                        Layout.bottomMargin:10
                        Heading { text:root.profile.identical ? "Matches CPU" : "Profile differences"; color:root.profile.identical?root.good:"white" }
                        Item { Layout.fillWidth:true }
                        LinuxButton { strCaption:"Copy CO and PBO to Tuning"; bButtonEnabled:root.idle && !!root.profile.staged; onButtonReleased:zen.stage() }
                    }
                    DataRow { title:"Setting"; entries:["Running processor","TOML profile"]; header:true; visible:!!root.profile.diffs?.length }
                    Repeater {
                        model:root.profile.diffs||[]
                        delegate: DataRow {
                            required property var modelData
                            required property int index
                            title:modelData.name
                            entries:[modelData.now,modelData.want]
                            alternate:index%2
                        }
                    }
                    Readings { Layout.topMargin:12; entries:root.profile.overview||[] }
                    Hint { visible:!!root.profile.margins; text:"CPU curve steps, core 0 to 7     " + (root.profile.margins||""); Layout.topMargin:12; color:"white" }
                    Hint { text:root.profile.note||""; visible:!!root.profile.note; Layout.topMargin:12 }
                }
            }

            ColumnLayout {
                visible:root.page===4 && !!root.health.cores
                Layout.fillWidth:true
                spacing:12
                RowLayout {
                    Layout.fillWidth:true
                    spacing:18
                    ColumnLayout {
                        Layout.preferredWidth: 7
                        Layout.fillWidth:true
                        Layout.alignment:Qt.AlignTop
                        spacing:1
                        Heading { text:"Core preference"; Layout.bottomMargin:10 }
                        DataRow { title:"Physical core"; entries:["Rank","Linux CPUs","CO steps"]; header:true }
                        Repeater {
                            model:root.health.cores||[]
                            delegate: DataRow {
                                required property var modelData
                                required property int index
                                title:"Core "+modelData.core
                                entries:[modelData.rank,modelData.threads,modelData.margin]
                                marked:modelData.rank==="1"
                                alternate:index%2
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.preferredWidth: 5
                        Layout.fillWidth:true
                        Layout.alignment:Qt.AlignTop
                        spacing:1
                        Heading { text:"Processor limits"; Layout.bottomMargin:10 }
                        DataRow { title:"Limit"; entries:["Fused","Current"]; header:true }
                        Repeater {
                            model:root.health.limits||[]
                            delegate: DataRow {
                                required property var modelData
                                required property int index
                                title:modelData.label
                                entries:[modelData.base,modelData.current]
                                alternate:index%2
                            }
                        }
                    }
                }
                Heading { text: bridge.cpu }
                Hint { text: "Boost ceiling   " + (root.health.boost||"—") + "        PBO scalar   " + (root.health.scalar||"—") }
            }

            ColumnLayout {
                visible:root.page===6
                Layout.fillWidth:true
                spacing:12
                RowLayout {
                    Layout.fillWidth:true
                    spacing:10
                    LinuxButton { strCaption:"Import recording"; bButtonEnabled:root.idle; onButtonReleased:importFile.open() }
                    LinuxButton { strCaption:"Open folder"; onButtonReleased:zen.folder("recordings") }
                    Item { Layout.fillWidth:true }
                    LinuxButton { strCaption:"Live telemetry"; onButtonReleased:settingsModel.zenIndex=0 }
                }
                Hint {
                    visible: !zen.recordings.length && !zen.loading
                    text:"No CSV or JSONL recordings"
                }
                ColumnLayout {
                    visible:zen.recordings.length>0
                    Layout.fillWidth:true
                    spacing:14
                    RowLayout {
                        Layout.fillWidth:true
                        spacing:10
                        ColumnLayout {
                            Hint { text:"Recording A" }
                            Choice {
                                id:logA
                                Layout.fillWidth:true
                                menuModel:zen.recordings.length ? zen.recordings : ["No recordings"]
                                currentIndex:Math.max(0,zen.recordings.indexOf(root.firstLog))
                                onMenuClicked:function(i){root.firstLog=zen.recordings[i]}
                            }
                        }
                        ColumnLayout {
                            Hint { text:"Recording B" }
                            Choice {
                                id:logB
                                Layout.fillWidth:true
                                menuModel:["No comparison"].concat(zen.recordings)
                                currentIndex:zen.recordings.indexOf(root.secondLog)+1
                                onMenuClicked:function(i){root.secondLog=i ? zen.recordings[i-1] : ""}
                            }
                        }
                        LinuxButton {
                            Layout.alignment:Qt.AlignBottom
                            objectName:"compareRuns"
                            strCaption:root.log2 ? "Compare" : "Analyze"
                            strBgColor:root.orange
                            bButtonEnabled:!zen.loading && root.log1!==root.log2
                            onButtonReleased:zen.analyze(root.log1,root.log2)
                        }
                    }
                    Hint { visible:!!root.log2 && root.log1===root.log2; text:"Select two different recordings."; color:"#ffb47e" }
                    ColumnLayout {
                        Layout.fillWidth:true
                        spacing:1
                        visible:zen.stats.names?.[0]===root.log1 && (zen.stats.names?.[1]||"")===root.log2
                        RowLayout {
                            Layout.bottomMargin:10
                            Hint { text:zen.stats.summary||""; color:"white" }
                            LinuxButton { strCaption:"Export A to XML"; strTooltip:"Phoronix XML includes hardware identifiers."; bButtonEnabled:!zen.loading; onButtonReleased:zen.request("export",root.log1) }
                            LinuxButton { visible:!!root.log2; strCaption:"Export B to XML"; strTooltip:"Phoronix XML includes hardware identifiers."; bButtonEnabled:!zen.loading; onButtonReleased:zen.request("export",root.log2) }
                        }
                        DataRow {
                            title:"Reading"
                            header:true
                            entries:root.log2 ? ["A mean","A peak","B mean","B peak","Mean B − A"] : ["Mean","Peak"]
                        }
                        Repeater {
                            model:zen.stats.rows||[]
                            delegate: DataRow {
                                required property var modelData
                                required property int index
                                title:modelData.name
                                entries:modelData.values
                                alternate:index%2
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                visible:root.page===5
                Layout.fillWidth:true
                spacing:12
                RowLayout {
                    Layout.fillWidth:true
                    Heading { text: root.health.kernel ? "Kernel  " + root.health.kernel : "System checks" }
                    Item { Layout.fillWidth:true }
                    LinuxButton { strCaption:"Reports folder"; onButtonReleased:zen.folder("reports") }
                    LinuxButton {
                        strCaption:"Save report"
                        strTooltip:"Reports may include hardware identifiers."
                        objectName:"saveReport"
                        strBgColor:root.orange
                        bButtonEnabled:root.idle
                        onButtonReleased:zen.request("report","")
                    }
                }
                Readings { entries:root.health.fields||[]; columns:body.width>1040 ? 5 : 3 }
                Hint {
                    visible:!!root.health.shaper
                    text: "Curve Shaper   ·   " + (root.health.shaper||"")
                    color:"#ffb47e"
                }
                ColumnLayout {
                    spacing:2
                    Layout.fillWidth:true
                    Repeater {
                        model:root.health.checks||[]
                        delegate: Rectangle {
                            id: card
                            required property var modelData
                            Layout.fillWidth:true
                            Layout.preferredHeight: checkRow.implicitHeight+24
                            color:root.surface
                            RowLayout {
                                id:checkRow
                                anchors { left:parent.left; right:parent.right; top:parent.top; margins:12 }
                                spacing:10
                                LabelText {
                                    Layout.preferredWidth:72
                                    text:String(card.modelData.status).toUpperCase()
                                    color:card.modelData.status==="pass"?root.good:"#ffb47e"
                                    font.weight:Font.DemiBold
                                }
                                Hint { Layout.preferredWidth:245; Layout.fillWidth:false; text:card.modelData.title; color:"white" }
                                Hint { text:card.modelData.detail; wrapMode:Text.Wrap }
                            }
                        }
                    }
                }
            }
        }
    }
    Dialogs.FileDialog {
        id: importFile
        property bool profile: root.page===3
        title: profile ? "Import profile" : "Import recording"
        nameFilters: profile ? ["ZenSMU (*.toml)"] : ["ZenSMU (*.csv *.jsonl)"]
        fileMode: Dialogs.FileDialog.OpenFile
        onAccepted: zen.importData(profile ? "profile" : "recording",importFile.selectedFile)
    }
    SimpleTextDialog {
        id: confirmBench
        objectName: "confirmBench"
        dialogTitle: "Run stability test?"
        dialogText: bench.summary + "\n\nSave your work first. An unstable system may crash. The test stops at 85 °C Tctl or on sensor loss."
        dialogWidth: 530
        dialogButtons: ["Run test","Cancel"]
        bIsRightButtonGradient:false
        dialogButtonColor:AouStyle.orange
        onModalDialogButtonClicked:function(i) {
            close()
            if (i===0) bridge.runZenTest(workload.currentIndex,bench.scope,bench.seconds,bench.passes,bench.percent)
        }
        onEscapeKeyPressed:close()
    }
}
