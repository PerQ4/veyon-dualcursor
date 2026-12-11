import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

ApplicationWindow {
    id: remote
    objectName: "remoteWindow"
    width: 1120
    height: 720
    minimumWidth: 900
    minimumHeight: 600
    visible: backend.remoteActive
    title: backend.remoteName + (backend.remoteViewOnly ? " — просмотр" : " — управление")
    color: Theme.background
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    onClosing: backend.closeRemote()
    onVisibleChanged: {
        if (visible)
            content.forceActiveFocus()
    }

    property bool dragging: false
    property string dragButton: "left"

    function nx(x) {
        if (streamImage.paintedWidth <= 0)
            return 0
        return (x - (streamImage.width - streamImage.paintedWidth) / 2) / streamImage.paintedWidth
    }

    function ny(y) {
        if (streamImage.paintedHeight <= 0)
            return 0
        return (y - (streamImage.height - streamImage.paintedHeight) / 2) / streamImage.paintedHeight
    }

    header: ToolBar {

        RowLayout {
            anchors.fill: parent
            spacing: 8

            Label {
                text: backend.remoteName
                color: Theme.text
                font.bold: true
                font.pixelSize: 14
            }
            Label {
                text: backend.remoteWidth + "×" + backend.remoteHeight
                color: Theme.muted
                font.pixelSize: 12
            }
            Item { Layout.fillWidth: true }
            Label {
                text: backend.remoteViewOnly ? "Только просмотр" : "Управление"
                color: backend.remoteViewOnly ? Theme.olive : Theme.green
                font.pixelSize: 12
                font.bold: true
            }
            Button { text: "Закрыть"; onClicked: backend.closeRemote() }
        }
    }

    Item {
        id: content
        anchors.fill: parent
        focus: true

        Component.onCompleted: forceActiveFocus()
        Keys.onPressed: backend.remoteKey(event.key, event.text, event.modifiers)

        Image {
            id: streamImage
            anchors.fill: parent
            anchors.margins: 10
            fillMode: Image.PreserveAspectFit
            cache: false
            asynchronous: true
            source: backend.remoteActive
                    ? "image://streams/" + backend.remoteId + "?v=" + backend.remoteRevision
                    : ""

            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton

                onPositionChanged: backend.remoteMouseMove(nx(mouse.x), ny(mouse.y))

                onPressed: {
                    if (backend.remoteViewOnly)
                        return
                    remote.dragging = true
                    remote.dragButton = mouse.button === Qt.RightButton ? "right" : "left"
                    backend.remoteClick(nx(mouse.x), ny(mouse.y), remote.dragButton, "down")
                }

                onReleased: {
                    if (!remote.dragging)
                        return
                    remote.dragging = false
                    backend.remoteClick(nx(mouse.x), ny(mouse.y), remote.dragButton, "up")
                }

                onDoubleClicked: {
                    if (backend.remoteViewOnly)
                        return
                    backend.remoteClick(nx(mouse.x), ny(mouse.y), "left", "dblclick")
                }

                onWheel: backend.remoteScroll(nx(wheel.x), ny(wheel.y), wheel.angleDelta.y)
            }
        }

        Rectangle {
            visible: !backend.remoteViewOnly
            width: 14
            height: 14
            radius: 7
            color: "#FF4D2D"
            border.color: "#FFFFFF"
            border.width: 1.5
            x: (streamImage.width - streamImage.paintedWidth) / 2
               + backend.remoteCursorX * streamImage.paintedWidth - width / 2
            y: (streamImage.height - streamImage.paintedHeight) / 2
               + backend.remoteCursorY * streamImage.paintedHeight - height / 2
        }

        Label {
            anchors.centerIn: parent
            visible: backend.remoteRevision < 1
            text: "Ожидание видеопотока..."
            color: Theme.muted
            font.pixelSize: 15
        }
    }
}
