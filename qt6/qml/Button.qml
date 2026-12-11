import QtQuick
import QtQuick.Templates as T
import "Theme.js" as Theme

T.Button {
    id: control
    implicitWidth: Math.max(84, textMetrics.width + 22)
    implicitHeight: 30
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
               ? (control.highlighted ? "#FFFFFF" : Theme.text)
               : Theme.disabled
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        renderType: Text.NativeRendering
    }

    background: Rectangle {
        implicitWidth: 84
        implicitHeight: 30
        radius: 4
        border.width: 1
        border.color: !control.enabled
                      ? "#C7D2E0"
                      : (control.highlighted
                         ? "#174A94"
                         : (control.down ? "#7A96B5" : (control.hovered ? "#6D9BD6" : "#9DB2CC")))

        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: !control.enabled
                       ? "#EEF2F8"
                       : (control.highlighted
                          ? (control.down ? "#1B4F9C" : (control.hovered ? "#7DB3FA" : "#5A9BF5"))
                          : (control.down ? "#DCE6F2" : (control.hovered ? "#FFFFFF" : "#FBFDFF")))
            }
            GradientStop {
                position: 0.48
                color: !control.enabled
                       ? "#E6ECF5"
                       : (control.highlighted
                          ? (control.down ? "#2E6BC4" : "#3A7BDE")
                          : (control.down ? "#CFDAE8" : "#F1F5FB"))
            }
            GradientStop {
                position: 1.0
                color: !control.enabled
                       ? "#DDE5F0"
                       : (control.highlighted
                          ? (control.down ? "#3A7BDE" : "#1B4F9C")
                          : (control.down ? "#C4D2E3" : "#DCE6F2"))
            }
        }

        // XP-like light top edge
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 1
            height: 1
            radius: 3
            color: !control.enabled ? "#F8FAFD" : (control.highlighted ? "#A8CCFF" : "#FFFFFF")
            opacity: control.down ? 0.25 : 0.95
        }

        // Darker bottom edge gives the button weight without a shadow effect.
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 1
            height: 1
            radius: 3
            color: !control.enabled ? "#CDD7E4" : (control.highlighted ? "#123A75" : "#B8C7DA")
            opacity: control.down ? 0.35 : 0.9
        }
    }
}
