import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: field
    property string label
    property string unit
    property string hint
    property int minimum: 0
    property int maximum: 600
    property int step: 1
    property var choices: []
    property int value: 0
    property string previous
    property bool localValue: false
    property color accent: "#ff762b"
    signal edited(int number)
    Layout.fillWidth: true
    Layout.preferredWidth: 1
    Layout.preferredHeight: 48
    radius: 3
    color: "#222"
    opacity: enabled ? 1 : 0.48
    border.color: input.activeFocus ? "#525252" : "transparent"
    function valid(n) {
        return Number.isInteger(n) && n >= minimum && n <= maximum &&
               (n-minimum)%step === 0 && (!choices.length || choices.includes(n))
    }
    function adjacent(direction) {
        return choices.length ? choices[choices.indexOf(value)+direction] : value + direction*step
    }
    function update(n) {
        if (valid(n) && n !== value) {
            if (localValue) value = n
            edited(n)
        }
        input.text = String(value)
    }
    function finish() {
        if (input.text === String(value)) return
        const n = /^-?[0-9]+$/.test(input.text) ? Number(input.text) : NaN
        if (!valid(n)) {
            input.text = String(value)
            invalid.open()
            return
        }
        update(n)
    }
    onValueChanged: input.text = String(value)
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 14
        spacing: 10
        Caption {
            Layout.fillWidth: true
            text: field.label
            font.weight: Font.Medium
            HoverHandler { id: titleHover }
            ToolTip.text: field.hint
            ToolTip.delay: 500
            ToolTip.visible: titleHover.hovered && !!field.hint
        }
        Caption { visible: !!field.previous; text: field.previous; color: "#d9b64a" }
        Rectangle {
            implicitWidth: 104
            implicitHeight: 31
            color: "#2d2d2d"
            border.color: input.activeFocus ? field.accent : "#494949"
            radius: 3
            TextField {
                id: input
                objectName: field.objectName + "Input"
                anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: arrows.left }
                color: field.previous ? field.accent : "white"
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                background: Item {}
                maximumLength: 8
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Component.onCompleted: text = String(field.value)
                onEditingFinished: field.finish()
                onAccepted: field.finish()
                Keys.onEscapePressed: { text = String(field.value); focus = false }
                Keys.onDownPressed: field.update(field.adjacent(-1))
                Keys.onUpPressed: field.update(field.adjacent(1))
                ToolTip {
                    id: invalid
                    text: field.choices.length ? "Choose an available value" : field.minimum+" to "+field.maximum+" in steps of "+field.step
                    timeout: 2500
                }
            }
            Column {
                id: arrows
                width: 24
                anchors { top:parent.top; bottom:parent.bottom; right:parent.right; margins:1 }
                Repeater {
                    model: [1,-1]
                    AbstractButton {
                        required property int modelData
                        property int direction: modelData
                        objectName: field.objectName + (direction === 1 ? "Up" : "Down")
                        Accessible.name: field.label + (direction === 1 ? " increase" : " decrease")
                        width: arrows.width
                        height: arrows.height/2
                        enabled: field.valid(field.adjacent(direction))
                        autoRepeat: true
                        hoverEnabled: true
                        opacity: enabled ? 1 : 0.3
                        background: Rectangle { color: parent.down ? "#505050" : parent.hovered ? "#454545" : "#252525" }
                        contentItem: Item {
                            Canvas {
                                width: 12; height: 8
                                anchors.centerIn: parent
                                rotation: direction === 1 ? 180 : 0
                                onPaint: {
                                    const ctx = getContext("2d")
                                    ctx.clearRect(0,0,width,height)
                                    ctx.lineWidth=1.6; ctx.strokeStyle=field.accent
                                    ctx.beginPath(); ctx.moveTo(2,2); ctx.lineTo(6,6); ctx.lineTo(10,2); ctx.stroke()
                                }
                            }
                        }
                        onClicked: field.update(field.adjacent(direction))
                    }
                }
            }
        }
        Caption { text: field.unit; Layout.preferredWidth: 39; color: "#bcbcbc" }
    }
}
