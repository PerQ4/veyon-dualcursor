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
    radius: 4
    color: computer.selected ? Theme.highlight : Theme.face
    border.width: 1
    border.color: computer.selected ? Theme.title : "#7A96B5"
    gradient: Gradient {
        GradientStop { position: 0.0; color: computer.selected ? "#6FA8F5" : "#FFFFFF" }
        GradientStop { position: 0.45; color: computer.selected ? "#316AC5" : "#F5F3EA" }
        GradientStop { position: 1.0; color: computer.selected ? "#1B4F9C" : "#D6D2C2" }
    }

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
                color: computer.selected ? Theme.highlightText : Theme.text
                font.pixelSize: 13
                font.bold: true
                elide: Text.ElideRight
            }
            CheckBox {
                checked: computer.selected
                onToggled: backend.selectComputer(computer.id, true)
            }
        }

        Image {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 120
            fillMode: Image.PreserveAspectFit
            horizontalAlignment: Image.AlignHCenter
            verticalAlignment: Image.AlignVCenter
            cache: false
            asynchronous: true
            source: "image://thumbnails/" + computer.id + "?v=" + computer.thumbRev
        }

        Label {
            Layout.fillWidth: true
            text: computer.meta
            color: computer.selected ? "#FFFFFF" : "#1A1A1A"
            font.pixelSize: 11
            elide: Text.ElideRight
        }

        Label {
            Layout.fillWidth: true
            text: computer.badges
            color: computer.selected ? Theme.highlightText : Theme.title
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
