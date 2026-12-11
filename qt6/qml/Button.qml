import QtQuick
import QtQuick.Templates as T
import "Theme.js" as Theme
import "."

T.Button {
    id: control
    implicitWidth: Math.max(80, textMetrics.width + 18)
    implicitHeight: 28
    padding: 0
    font.family: Theme.font
    font.pixelSize: Theme.fontSize
    font.bold: false

    TextMetrics {
        id: textMetrics
        font: control.font
        text: control.text
    }

    contentItem: Text {
        text: control.text
        color: control.enabled ? Theme.text : Theme.disabled
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        renderType: Text.NativeRendering
    }

    background: Rectangle {
        implicitWidth: 80
        implicitHeight: 28
        color: (control.down || control.checked) ? "#a0a0a0" : Theme.face
        border.width: 0

        Rectangle {
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 1
            color: (control.down || control.checked) ? Theme.shadow : Theme.light
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            color: (control.down || control.checked) ? Theme.shadow : Theme.light
        }
        Rectangle {
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 1
            color: (control.down || control.checked) ? Theme.light : Theme.dark
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: (control.down || control.checked) ? Theme.light : Theme.dark
        }
    }
}
