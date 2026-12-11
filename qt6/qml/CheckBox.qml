import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T
import QtQuick.Controls.impl
import "Theme.js" as Theme
import "."

T.CheckBox {
    id: control

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             implicitIndicatorHeight + topPadding + bottomPadding)

    padding: 3
    spacing: 6
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    indicator: Rectangle {
        implicitWidth: 14
        implicitHeight: 14
        x: control.text ? (control.mirrored ? control.width - width - control.rightPadding : control.leftPadding) : control.leftPadding + (control.availableWidth - width) / 2
        y: control.topPadding + (control.availableHeight - height) / 2
        color: Theme.field
        radius: 2
        border.width: 1
        border.color: "#7A96B5"

        Rectangle {
            anchors.left: parent.left
            anchors.top: parent.top
            width: parent.width
            height: 1
            color: Theme.muted
        }
        Rectangle {
            anchors.left: parent.left
            anchors.top: parent.top
            width: 1
            height: parent.height
            color: Theme.muted
        }

        Text {
            anchors.centerIn: parent
            text: "✓"
            visible: control.checkState === Qt.Checked
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: 13
            font.bold: true
        }
    }

    contentItem: CheckLabel {
        leftPadding: control.indicator && !control.mirrored ? control.indicator.width + control.spacing : 0
        rightPadding: control.indicator && control.mirrored ? control.indicator.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? Theme.text : Theme.disabled
    }
}
