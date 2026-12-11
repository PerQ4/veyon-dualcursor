import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Templates as T
import "Theme.js" as Theme
import "."

T.TabButton {
    id: control
    implicitWidth: Math.max(80, contentItem.implicitWidth + 18)
    implicitHeight: 28
    padding: 0
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    contentItem: Text {
        text: control.text
        color: control.enabled ? Theme.text : Theme.disabled
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: 3
        color: control.checked ? Theme.surface : Theme.surfaceAlt
        border.width: 1
        border.color: control.checked ? Theme.accent : Theme.border
        Rectangle {
            visible: control.checked
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            color: Theme.light
        }
    }
}
