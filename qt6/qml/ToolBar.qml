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
        implicitHeight: 34
        color: Theme.face
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: Theme.shadow
        }
    }
}
