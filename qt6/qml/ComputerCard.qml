import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Rectangle {
    id: card
    property var computer
    signal openRemote()

    width: 300
    height: 224
    radius: 6
    color: computer.selected ? Theme.accentSoft : Theme.surface
    border.width: computer.selected ? 2 : 1
    border.color: computer.selected ? Theme.accent : Theme.border

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 9
        spacing: 5

        RowLayout {
            Layout.fillWidth: true
            spacing: 7

            Rectangle {
                width: 9
                height: 9
                radius: 5
                color: computer.online ? Theme.green : Theme.red
            }
            Label {
                Layout.fillWidth: true
                text: computer.name
                color: computer.selected ? Theme.accent : Theme.text
                font.pixelSize: 13
                font.bold: true
                elide: Text.ElideRight
            }
            CheckBox {
                checked: computer.selected
                onToggled: backend.selectComputer(computer.id, true)
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 120
            color: "#0F172A"
            radius: 4
            border.width: 1
            border.color: Theme.border

            Image {
                anchors.fill: parent
                anchors.margins: 3
                fillMode: Image.PreserveAspectFit
                horizontalAlignment: Image.AlignHCenter
                verticalAlignment: Image.AlignVCenter
                cache: false
                asynchronous: true
                source: "image://thumbnails/" + computer.id + "?v=" + computer.thumbRev
            }
        }

        Label {
            Layout.fillWidth: true
            text: computer.meta
            color: Theme.muted
            font.pixelSize: 11
            elide: Text.ElideRight
        }

        Label {
            Layout.fillWidth: true
            text: computer.badges
            color: computer.selected ? Theme.accent : Theme.title
            font.pixelSize: 11
            font.bold: true
            elide: Text.ElideRight
        }
    }

    TapHandler {
        acceptedButtons: Qt.LeftButton
        onTapped: backend.selectComputer(card.computer.id, false)
        onDoubleTapped: card.openRemote()
    }
}
