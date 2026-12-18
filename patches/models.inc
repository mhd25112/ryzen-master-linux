    // Stand-ins for the specific QObjects used by the retained AMD pages.
    QtObject {
        id: commonModel
        property int iSelectedPage: 1
        property int iSelectedHardware: 1
        property bool bAppStateMetrics: iSelectedPage === 1
        property bool bAppStateTuning: iSelectedPage === 2
        property bool bAppStateSettings: iSelectedPage === 3
        property bool bAppStateStressTest: bridge.running && bAppStateMetrics
        property bool bAppStateAutomaticCpuCurveOptimizer: false
        property bool bAppStateManualCpuCurveOptimizer: false
        property bool bIsTuningSupported: true
        property bool bTuningEULAAccepted: false
        property bool bIsProfilePageSelected: false
        property bool bComponentModified: false
        property var strTuningViews: ["Basic", "Advanced"]
        property string strProcessorName: bridge.cpu
        property var hardwareListModel: bridge.hardware
        property bool bIsAllControlsAreContractedOrExpanded: true
        function setAllControlsExpandState(expanded) {
            bIsAllControlsAreContractedOrExpanded = expanded
            liveStatusModel.bIsLiveStatusControlCPUMetricsExpanded = expanded
            coreModel.bIsCoresControlMetricsExpanded = expanded
            ocModel.bIsOcModeControlMetricsExpanded = expanded
            apuGfxModel.bIsApuGfxControlMetricsExpanded = expanded
            cpuCurveOptimizerModel.bIsCpuCurveOptimizerControlMetricsExpanded = expanded
            cpuCurveOptimizerModel.bIsCpuCurveOptimizerControlTuningExpanded = expanded
            for (let g of bridge.systemGroups) g.bIsSystemModelControlCompExpanded = expanded
            for (let g of bridge.memoryGroups) g.bIsMemoryControlMetricsExpanded = expanded
        }
        function checkExpandedStateForAllcontrols() {
            if (bAppStateTuning) bIsAllControlsAreContractedOrExpanded = cpuCurveOptimizerModel.bIsCpuCurveOptimizerControlTuningExpanded
            else if (iSelectedHardware === 0) bIsAllControlsAreContractedOrExpanded = bridge.systemGroups.every(g => g.bIsSystemModelControlCompExpanded)
            else if (iSelectedHardware === 2) bIsAllControlsAreContractedOrExpanded = bridge.memoryGroups.every(g => g.bIsMemoryControlMetricsExpanded)
            else bIsAllControlsAreContractedOrExpanded = liveStatusModel.bIsLiveStatusControlCPUMetricsExpanded && coreModel.bIsCoresControlMetricsExpanded && ocModel.bIsOcModeControlMetricsExpanded
        }
        function handleTabSwitch(tab) {
            if (tab === 2 && !bTuningEULAAccepted) { launcherWindow.showEulaPopup = true; return }
            if (tab === 2) iSelectedHardware = 1
            iSelectedPage = tab
            checkExpandedStateForAllcontrols()
        }
        onISelectedHardwareChanged: Qt.callLater(checkExpandedStateForAllcontrols)
    }
    QtObject {
        id: settingsModel
        property bool bLatestInstallerAvailable: false
        property bool bApplyRequired: false
        property int iSelectedIndex: 0
        property int iStressTestMinValue: 1
        property int iStressTestMaxValue: 600
        property int iStressTestDuration: 10
        property bool bIsAppModeInHybridMode: true
        property int zenIndex: 0
        property var zenList: [
            {strMenuName:"Telemetry",iMenuIndex:0,bSettingModified:false,strImagePath:"qrc:/Img/metrics-icon.png",strImagePathSelected:"qrc:/Img/metrics-icon.png"},
            {strMenuName:"Memory",iMenuIndex:1,bSettingModified:false,strImagePath:"qrc:/Img/ram-icon.png",strImagePathSelected:"qrc:/Img/ram-icon-selected.png"},
            {strMenuName:"Stability",iMenuIndex:2,bSettingModified:false,strImagePath:"qrc:/Img/stress-test.png",strImagePathSelected:"qrc:/Img/stress-test.png"},
            {strMenuName:"Profiles",iMenuIndex:3,bSettingModified:false,strImagePath:"qrc:/Img/save-icon.png",strImagePathSelected:"qrc:/Img/save-icon.png"},
            {strMenuName:"Processor",iMenuIndex:4,bSettingModified:false,strImagePath:"qrc:/Img/cpu-icon.png",strImagePathSelected:"qrc:/Img/cpu-icon-selected.png"},
            {strMenuName:"Diagnostics",iMenuIndex:5,bSettingModified:false,strImagePath:"qrc:/Img/settings-about.png",strImagePathSelected:"qrc:/Img/settings-about-selected.png"},
            {strMenuName:"Recordings",iMenuIndex:6,bSettingModified:false,strImagePath:"qrc:/Img/clock-speed-icon.png",strImagePathSelected:"qrc:/Img/clock-speed-icon.png"}]
        property var menuList: [
            {strMenuName:"General",iMenuIndex:0,bSettingModified:false,strImagePath:"qrc:/Img/settings-general.png",strImagePathSelected:"qrc:/Img/settings-general-selected.png"},
            {strMenuName:"Results",iMenuIndex:1,bSettingModified:false,strImagePath:"qrc:/Img/metrics-icon.png",strImagePathSelected:"qrc:/Img/metrics-icon.png"}]
    }
    QtObject {
        id: systemModel
        property var listSystemControlCompDashboard: bridge.systemGroups
        property bool bIsLiveStatusSystemDashboardCompVisible: bridge.gauges.some(g => g.bLiveStatusSystemCompVisible)
        function bIsSystemControlCompIndexLiveStatus(i) {return i===0}
        function bIsSystemControlCompIndexSystem(i) {return i===1}
        function bIsSystemControlCompIndexCPU(i) {return i===2}
        function bIsSystemControlCompIndexRAM(i) {return i===3}
        function toggleAllLiveStatusSystemComponentVisiblity(v) {for (let g of bridge.gauges) g.bLiveStatusSystemCompVisible = v}
    }
    QtObject {
        id: liveStatusModel
        property bool bIsLiveStatusControlCPUMetricsExpanded: true
        property bool bIsLiveStatusCpuMetricsCompVisible: bridge.gauges.some(g => g.bLiveStatusCPUCompVisible)
        property var currentLiveStatusModel: bridge.gauges
        function toggleAllLiveStatusCPUComponentVisiblity(v) {for (let g of bridge.gauges) g.bLiveStatusCPUCompVisible = v}
    }
    QtObject {
        id: coreModel
        property bool bIsCoresControlMetricsExpanded: true
        property int iCoresPeakSpeed: bridge.live.peak
        property int iMaxCoreSpeed: bridge.top
        property int iMinCoreSpeed: 0
        property string strMaxCpuSpeed: String(bridge.top)
        property string strCoresGroupName: "Cores"
        property bool bActiveCCDModeSupported: bridge.chips.length > 1
        property bool bActiveCCDModeCombiSupportedMetrics: false
        property string strActiveCCDModeName: "Active CCDs"
        property string strActiveCCDModeCombiName: ""
        property int iMetricsCCDCount: bridge.chips.length
        property int iActiveCCDModeCombiMetrics: 0
        property int iCoresViewSelectionDashboard: 0
        property bool bCCDScrollableCoresViewDashboard: false
        property var listCCDModel: bridge.chips
        function updateCCDMetricsSelectionPanelButton() {
            let n = listCCDModel.filter(c => c.bCCDMetricsVisible).length
            for (let c of listCCDModel) c.bCCDMetricsSelectionPanelEnable = n > 1 || !c.bCCDMetricsVisible
        }
        function updateMetricsCoresViewButton(i) {bridge.coreFilter(i)}
    }
    QtObject {
        id: ocModel
        property bool bIsOcModeControlMetricsExpanded: true
        property string strCurrentOcModeVal: bridge.live.epp
        property var advancedOcModeModelCurrent: bridge.controls
        property bool bIsOcModeSupported: true
        property int iOCModeSwitchIndex: 0
        property var ocModeObjTuningSwitchList: ({
            listStrSwitchCompName: ["Power profile","PBO limits"],
            listStrSwitchToolTip: ["System76 power profile for this session","Zero leaves a limit unchanged."],
            listBSwitchVisible: [true,true]})
        property var advancedOcModeModelTuning: bridge.limits
    }
    QtObject {
        id: cpuCurveOptimizerModel
        property bool bIsCpuCurveOptimizerControlMetricsExpanded: true
        property bool bIsCpuCurveOptimizerDashboardSupported: bridge.smuOffsets.length === bridge.offsets.length
        property bool bIsCurveOptimizerDashboardModeNotInOFFState: bIsCpuCurveOptimizerDashboardSupported
        property bool cpuCurveOptimizerOffsetMetricsAllCoresVisible: false
        property bool cpuCurveOptimizerOffsetMetricsPerCoreVisible: bIsCpuCurveOptimizerDashboardSupported
        property bool cpuCurveOptimizerOffsetMetricsPerDieVisible: false
        property var cpuCurveOptimizerOffsetMetricsAllCores: [{iCpuCoOffsetValMetrics:0}]
        property var cpuCurveOptimizerDashboardDisplayOffsetPerCore: bridge.smuOffsets
        property string strCpuCurveOptimizerModeMetrics: "Readback • per core"
        property bool bIsCpuCurveOptimizerControlTuningExpanded: true
        property bool bIsCpuCurveOptimizerControlProfileExpanded: true
        property bool bIsCpuCurveOptimizerTuningVisible: true
        property bool bShowCurveOptimizerAdditionalHelpIcon: false
        property string strCurveOptimizerAdditionalHelpToolTip: ""
        property bool bCoButtonInModeVisible: false
        property bool bCpuCoAutomaticStatusVisible: false
        property string strCurveOptimizerButtonText: ""
        property string strCpuCoModeButtonIconSource: ""
        property string strCpuCoAutomaticStatusToolTip: ""
        property int iCpuCurveOptimizerModeIndexTuning: 0
        property int iCpuCoMinOffsetValue: -35
        property int iCpuCoMaxOffsetValue: 30
        property int iCpuCoOffsetStepsize: 1
        property var modeSwitchData: ({
            listStrSwitchCompName: ["Keep current","All cores","Per core"],
            listStrSwitchToolTip: ["Skip Curve Optimizer changes","The same offset on every core","Set every physical core separately"],
            listBSwitchVisible:[true,true,true],listBSwitchEnabled:[true,true,true]})
    }
    QtObject {
        id: memoryModel
        property var listAllMemoryControls: bridge.memoryGroups
        function getTitleString() { return bridge.live.total + " GiB usable" }
    }
    QtObject {
        id: apuGfxModel
        property bool bIsProcSupportsApuGfxMetrics: bridge.live.gpu
        property bool bIsApuGfxControlMetricsExpanded: true
        property bool bApuGfxModeMetricsVisible: false
        property bool bCurrentApuGfxClockVisible: bridge.live.gfxclk !== ""
        property bool bCurrentApuGfxVoltageVisible: bridge.live.gfxv !== ""
        property bool bCurrentApuGfxCurveOffsetVisible: bridge.igpuAvailable
        property bool bCurrentApuGfxCurveOptimizerVisible: false
        property string strApuGfxClockUnit: "MHz"
        property string strApuGfxModeMetrics: ""
        property string strApuGfxVoltageUnit: "V"
        property string strCurrentApuGfxClock: bridge.live.gfxclk
        property string strCurrentApuGfxCurveOffset: String(bridge.igpuValue)
        property string strCurrentApuGfxVoltage: bridge.live.gfxv
        property string strMetricsGfxCurveOptimizer: ""
        property string strNameApuGfxClock: "Graphics clock"
        property string strNameApuGfxCurveOffset: "Integrated GPU curve"
        property string strNameApuGfxCurveOptimizer: ""
        property string strNameApuGfxVoltage: "VDDGFX"
    }
