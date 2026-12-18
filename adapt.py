"""Version-locked Qt port. All original line numbers refer to AMD build 5621.
Only apply this to the files recovered from the verified PE in resources.py.
"""

import hashlib, json, re, shutil, subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

here = Path(__file__).resolve().parent


def adapt(original, stage, output):
    root = stage / "Qml"
    patches = here / "patches"
    shutil.copytree(original, stage, dirs_exist_ok=True)

    def file(name):
        return (patches / name).read_text() + "\n"

    def edit(name, *parts):
        p = root / name
        lines = p.read_text().splitlines(True)
        p.write_text(
            "".join(
                "".join(lines[a[0] - 1 : a[1]]) if isinstance(a, tuple) else a + "\n" for a in parts
            )
        )

    # Qt Quick Window supplies the Win32 caption event hooks. Preserve the
    # original overclocking warning, only transition on explicit acceptance.
    edit(
        "PageHandler.qml",
        (1, 19),
        "Window {",
        (21, 24),
        (53, 61),
        (65, 65),
        (69, 89),
        file("window.inc"),
        file("models.inc"),
        (219, 239),
        (242, 243),
        (245, 246),
        (347, 376),
        "                        CommonModel.handleTabSwitch(iPageSelectedTuning)\n                    }",
        (384, 401),
        (403, 411),
        "\n}",
    )
    edit(
        "Common/Window/WindowChrome.qml",
        (1, 64),
        """
        MouseArea {
            anchors.fill: parent
            onPressed: launcherWindow.startSystemMove()
            onDoubleClicked: maxButton.buttonReleased()
        }
        """,
        (97, 212),
        "                onClicked: CommonModel.handleTabSwitch(iPageSelectedMetrics)",
        (226, 246),
        "                onClicked: CommonModel.handleTabSwitch(iPageSelectedTuning)",
        (258, 277),
        "                onClicked: CommonModel.handleTabSwitch(iPageSelectedSettings)",
        (290, 297),
        file("zentab.inc"),
        (298, 328),
        file("stressbutton.inc"),
        (401, 491),
    )
    # Retain the original hardware navigation, stress dialog and page loaders.
    edit(
        "BaseItem.qml",
        (1, 26),
        (43, 55),
        file("body.inc"),
        (216, 223),
        "            columns: 2; rows: 2",
        (226, 227),
        (613, 644),
        "                                    highlight: index === CommonModel.iSelectedHardware",
        (646, 646),
        "                                    enabled: true\n                                    activeState: false",
        (650, 652),
        (655, 672),
        "                                    onClicked: SettingsModel.iSelectedIndex = index",
        (679, 682),
        (724, 735),
        file("loaders.inc"),
    )
    edit("System/SystemMetricsPage.qml", (1, 443), (460, 462))
    edit(
        "CPU/CPUMetricsPage.qml",
        (1, 545),
        '                        CustomText { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: "OS preferred cores  ★"; color: AouStyle.grey }',
        (600, 715),
        '                                                                text: ""',
        (718, 918),
        (1167, 1244),
        (1344, 1346),
    )
    edit("Memory/MemoryMetricsPage.qml", (1, 135), (328, 409))
    # Use AMD's actual RAM page, expanders and spin boxes. Keep only the
    # firmware paths that can be mapped to AOD and verified through UMC.
    edit(
        "Memory/MemoryTuningPage.qml",
        (1, 23),
        """
    property bool idle: !bridge.busy && !bridge.running && !zen.loading && bridge.ready
    Component.onCompleted: { if(idle && !memTune.changes) memTune.action("read") }
        """,
        (81, 85),
        (87, 101),
        (109, 109),
        "                Layout.topMargin: 22",
        (110, 118),
        file("ramhead.inc"),
        (324, 325),
        "                model: memTune.groups",
        (327, 327),
        "                    property bool bControlExpandedVal: true",
        (331, 336),
        "                    showExpanderBtn: true",
        (340, 356),
        (358, 359),
        (361, 364),
        """                                        sourceComponent: compSpinBox
                                        Component {""",
        (516, 518),
        (523, 529),
        """                                                objectName: "ramField"+modelData.iConfigID
                                                enabled: itemMemoryTuning.idle
                                                backgroundColor: Number(value)!==modelData.current ? "#40361e" : AouStyle.black32""",
        (531, 546),
        """                                                toLimit: to
                                                property bool editorReady:false
                                                Component.onCompleted: editorReady=true
                                                onValueChanged: {
                                                    if(editorReady && value!==undefined && Number.isInteger(Number(value)))
                                                        memTune.edit(modelData.iConfigID,Number(value))
                                                }""",
        (634, 640),
        (659, 662),
        (668, 668),
    )
    # Remove Windows-only automatic overclocking and reset flows. Reconnect
    # the actual Control Mode, PBO and Curve Optimizer editors to staged data.
    edit("Common/Component/CustomCOSwitchControl.qml", (1, 91), (190, 529), (545, 550))
    edit(
        "CPU/CPUTuningPage.qml",
        (1, 26),
        (103, 107),
        "        visible: true",
        (110, 123),
        (131, 131),
        "                Layout.topMargin: 22",
        (132, 142),
        "                    dropDownVisible: false; appModeTextVisible: false",
        (156, 187),
        (203, 206),
        "                                baseView.openStress()",
        (208, 213),
        file("notice.inc"),
        "            CustomSwitchControl {",
        (225, 225),
        "                    Layout.fillWidth: true\n                    Layout.preferredHeight: 48\n                    iCompHeight: 48\n                    Layout.topMargin: 10",
        (228, 237),
        """
                    onValueChanged: function(value) { OcModel.iOCModeSwitchIndex = Number(value) }
                    onITuningValueChanged: vValue = iTuningValue
            }
         """,
        file("profile.inc"),
        (314, 316),
        "                visible: OcModel.iOCModeSwitchIndex === 1",
        (318, 331),
        "                            sourceComponent: compSpinBox",
        (341, 365),
        (372, 378),
        (432, 434),
        "            }",
        (646, 705),
        (712, 712),
        (718, 721),
        """
                            onValueChanged: function(value) { CpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning = Number(value) }
                        }
                        Repeater {
                            model: CpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning === 1 ? bridge.allOffsets :
                                   CpuCurveOptimizerModel.iCpuCurveOptimizerModeIndexTuning === 2 ? bridge.offsets : []
         """,
        (911, 915),
        "                                name: modelData.label\n                                enabled: true",
        (919, 924),
        (933, 945),
        (856, 876),
        file("actions.inc"),
        "        }\n    }\n}",
    )
    shutil.copy2(patches / "LinuxSettings.qml", root / "Settings/LinuxSettings.qml")
    shutil.copy2(patches / "ZenPage.qml", root / "Settings/ZenPage.qml")
    shutil.copy2(patches / "LinuxButton.qml", root / "Common/Component/LinuxButton.qml")

    def sub(name, a, b):
        p = root / name
        s = p.read_text()
        if a not in s:
            raise ValueError(name + " missing " + a)
        p.write_text(s.replace(a, b))

    sub(
        "Common/Window/WindowChrome.qml",
        "launcherWindow.setScreenState(Qt.WindowMinimized)",
        "launcherWindow.showMinimized()",
    )
    sub(
        "PageHandler.qml",
        "property bool g_bIsWindowMaximzied: false",
        "readonly property bool g_bIsWindowMaximzied: visibility === Window.Maximized",
    )
    sub("Common/Style/Style.qml", '"Segoe UI Semibold"', '"Noto Sans"')
    sub("Common/Style/Style.qml", '"Segoe UI"', '"Noto Sans"')
    sub(
        "CPU/CPUMetricsPage.qml",
        "visible: (!(CoreModel.bCoreRankingModeDashboard))",
        "visible: true",
    )
    sub("CPU/CPUMetricsPage.qml", "Fastest cores only", "OS preferred cores")
    sub("Memory/MemoryMetricsPage.qml", "modelData.isCoupleModeControl()", "false")
    sub(
        "Common/Component/CoresMetricsControl.qml",
        "triggered: mouseArea.containsMouse",
        "triggered: mouseAreaCoreType.containsMouse",
    )
    for name in ["Common/Dialogs/ModalDialog.qml", "Common/Component/CustomMenu.qml"]:
        p = root / name
        p.write_text(re.sub(r"(?m)^    Accessible\.[^\n]*\n", "", p.read_text()))
    sub("CPU/CPUMetricsPage.qml", 'name: qsTr("Control Mode")', 'name: qsTr("Energy Preference")')
    sub(
        "Common/Component/BackgroundWithShadow.qml",
        "layer.enabled: enableLayerEffect",
        "layer.enabled: false",
    )
    sub(
        "Common/Component/RoundedItem.qml", "layer.enabled: item.radius > 0", "layer.enabled: false"
    )
    sub(
        "Common/Component/StressTestPopup.qml",
        'qsTr("Select the hardware and the length of time the stress test should run for.")',
        'qsTr("CPU range") + "  ·  " + bridge.threadChoices[bridge.scope] + "\\n" + qsTr("Choose a workload and duration. Stop at 85 °C Tctl.")',
    )
    sub("Common/Component/StressTestPopup.qml", 'text: qsTr("Hardware")', 'text: qsTr("Workload")')
    # Qt 6 on Linux reparents menu entries into a ListView. The original
    # Repeater tried to reorder items whose parent had already changed.
    sub(
        "Common/Component/SettingDropdown.qml",
        "Repeater {\n            id: menuRepeater",
        """Instantiator {
            id: menuRepeater
            onObjectAdded: function(i, item) { dropdownMenu.insertItem(i, item) }
            onObjectRemoved: function(i, item) { dropdownMenu.removeItem(item) }""",
    )
    # The Windows modules were registered by main() in the PE. Linux
    # implements this subset using the root QML context and a Python QObject.
    names = r"\b(CommonModel|CoreModel|SystemModel|SettingsModel|CpuCurveOptimizerModel|ApuGfxModel|LiveStatusModel|OcModel|MemoryModel)\b"
    for p in root.rglob("*.qml"):
        # Leave Windows-only pages untouched in the resource archive. The
        # Linux loader never presents them or their inactive firmware flows.
        if p.name in {
            "SystemTuningPage.qml",
            "SettingsControls.qml",
            "SettingsGeneralPage.qml",
            "SettingsPopup.qml",
            "SettingsPreferencesPage.qml",
        }:
            continue
        before = s = p.read_text()
        s = re.sub(r"(?m)^import (?:CustomQml|AOU\w+Model) 1\.0\s*$", "", s)
        s = re.sub(names, lambda m: m[0][0].lower() + m[0][1:], s)
        if s != before:
            p.write_text(s)
    sub(
        "BaseItem.qml",
        "model: settingsModel.menuList",
        "model: commonModel.iSelectedPage === 4 ? settingsModel.zenList : settingsModel.menuList",
    )
    sub(
        "BaseItem.qml",
        "modelData.iMenuIndex === settingsModel.iSelectedIndex",
        "modelData.iMenuIndex === (commonModel.iSelectedPage === 4 ? settingsModel.zenIndex : settingsModel.iSelectedIndex)",
    )
    sub(
        "BaseItem.qml",
        "visible: bSettingState",
        "visible: bSettingState || commonModel.iSelectedPage === 4",
    )
    sub(
        "BaseItem.qml",
        "onClicked: settingsModel.iSelectedIndex = index",
        "onClicked: { if (commonModel.iSelectedPage === 4) settingsModel.zenIndex = index; else settingsModel.iSelectedIndex = index }",
    )
    # Keep page headings and remove the redundant current-state eyebrow.
    for page in (
        "CPU/CPUMetricsPage.qml",
        "System/SystemMetricsPage.qml",
        "Memory/MemoryMetricsPage.qml",
    ):
        p = root / page
        s = p.read_text()
        begin = s.index(
            "            CustomText {\n                text: commonModel.bAppStateStressTest"
        )
        finish = s.index("            RowLayout {", begin)
        p.write_text(
            s[:begin]
            + "            RowLayout {\n                Layout.topMargin: 22"
            + s[finish + len("            RowLayout {") :]
        )
    for button in ("settingsButton", "metricsButton", "tuningButton"):
        sub(
            "Common/Window/WindowChrome.qml",
            "id: " + button + "\n",
            "id: " + button + '\n                objectName: "' + button + '"\n',
        )
    sub(
        "Common/Component/CustomSpinBox.qml",
        "index = memoryModel.getBufferIndexFromValue(iConfigID, iDataType, Number.fromLocaleString(Qt.locale(), inputText))",
        """var requested = Number.fromLocaleString(Qt.locale(), inputText)
            index = dataBuffer.indexOf(requested)
            if (index < 0) {
                textComboBox.text = String(value)
                return value
            }""",
    )
    sub(
        "Memory/MemoryTuningPage.qml",
        "name: modelData.strDisplayName",
        'name: modelData.strDisplayName + (Number(value)!==modelData.current ? "   ·   " + modelData.current : "")',
    )
    rcc = ET.Element("RCC")
    qres = ET.SubElement(rcc, "qresource", prefix="/")
    report = {}
    for p in sorted(stage.rglob("*")):
        if p.suffix in (".qml", ".png"):
            n = str(p.relative_to(stage))
            ET.SubElement(qres, "file", alias=n).text = n
            q = original / n
            report[n] = {
                "amd_sha256": hashlib.sha256(q.read_bytes()).hexdigest() if q.exists() else None,
                "linux_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
    ET.ElementTree(rcc).write(stage / "assets.qrc", encoding="utf-8")
    output.mkdir(exist_ok=True, parents=True)
    (output / "sources.json").write_text(json.dumps(report, indent=2) + "\n")
    from PySide6 import __path__

    tool = Path(__path__[0]) / "Qt/libexec/rcc"
    subprocess.run(
        [
            str(tool),
            "--binary",
            "--no-compress",
            str(stage / "assets.qrc"),
            "-o",
            str(output / "ryzen.rcc"),
        ],
        check=True,
    )


if __name__ == "__main__":
    adapt(here / "amd", here / "stage", here / "app")
