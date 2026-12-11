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
        color: !control.enabled
               ? Theme.disabled
               : (control.checked ? Theme.title : Theme.text)
        font.family: control.font.family
        font.pixelSize: control.font.pixelSize
        font.bold: control.checked
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: 3
        border.width: 1
        border.color: control.checked ? Theme.accent : Theme.border
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: control.checked ? "#FFFFFF" : (control.hovered ? "#FBFDFF" : "#F4F8FE")
            }
            GradientStop {
                position: 0.55
                color: control.checked ? Theme.surface : (control.hovered ? "#EDF4FD" : "#E4EDF9")
            }
            GradientStop {
                position: 1.0
                color: control.checked ? Theme.surfaceAlt : (control.hovered ? "#DCE8F7" : "#CFDDEF")
            }
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: 1
            radius: 2
            color: "#FFFFFF"
            opacity: control.checked ? 1.0 : 0.7
        }
    }
}
