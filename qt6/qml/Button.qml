import QtQuick
import QtQuick.Templates as T
import "Theme.js" as Theme

T.Button {
    id: control
    implicitWidth: Math.max(82, textMetrics.width + 20)
    implicitHeight: 28
    padding: 0
    font.family: Theme.font
    font.pixelSize: Theme.fontSize
    font.bold: control.highlighted

    TextMetrics {
        id: textMetrics
        font: control.font
        text: control.text
    }

    contentItem: Text {
        text: control.text
        color: control.enabled
               ? (control.highlighted ? Theme.highlightText : Theme.text)
               : Theme.disabled
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        renderType: Text.NativeRendering
    }

    background: Rectangle {
        implicitWidth: 82
        implicitHeight: 28
        radius: 4
        border.width: 1
        color: control.highlighted
               ? (control.down ? "#1E4F9C" : (control.hovered ? "#3A7BDE" : Theme.accent))
               : (control.down ? "#E2E8F0" : (control.hovered ? "#F8FBFF" : Theme.surfaceAlt))
        border.color: control.highlighted
                      ? "#1E4F9C"
                      : (control.hovered ? "#7BA7E0" : Theme.border)

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: 1
            radius: 3
            color: control.highlighted ? "#8FB8F0" : "#FFFFFF"
        }
    }
}
