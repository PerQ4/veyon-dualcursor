import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T
import "Theme.js" as Theme
import "."

T.ToolBar {
    id: control
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding)
    topPadding: 3
    bottomPadding: 3
    leftPadding: 4
    rightPadding: 4
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    background: Rectangle {
        implicitHeight: 36
        color: Theme.face
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#FFFFFF" }
            GradientStop { position: 0.45; color: "#F5F3EA" }
            GradientStop { position: 1.0; color: "#D6D2C2" }
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 2
            color: Theme.blueLight
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: Theme.title
        }
    }
}
