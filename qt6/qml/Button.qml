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
               ? (control.highlighted ? Theme.titleText : Theme.text)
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
        radius: 3
        border.width: 1
        border.color: control.highlighted ? "#003C74" : (control.down ? "#003C74" : "#7A96B5")

        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: control.highlighted
                       ? (control.down ? "#1B4F9C" : "#6FA8F5")
                       : (control.down ? "#D6D2C2" : "#FFFFFF")
            }
            GradientStop {
                position: 0.55
                color: control.highlighted
                       ? (control.down ? "#2E6BC4" : "#3A7BDE")
                       : (control.down ? "#ECE9D8" : "#F5F3EA")
            }
            GradientStop {
                position: 1.0
                color: control.highlighted
                       ? (control.down ? "#3A7BDE" : "#1B4F9C")
                       : (control.down ? "#ECE9D8" : "#D6D2C2")
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: 1
            color: control.highlighted ? "#A8C8F8" : "#FFFFFF"
        }
    }
}
