import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Rectangle {
    id: card
    property var computer
    signal openRemote()

    width: 300
    height: 224
    radius: 10
    color: computer.selected ? "#172540" : "#11192B"
    border.width: 2
    border.color: computer.selected ? "#3B82F6" : "#263248"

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
                color: computer.online ? "#22C55E" : "#EF4444"
            }
            Label {
                Layout.fillWidth: true
                text: computer.name
                color: "#F8FAFC"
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
            color: "#94A3B8"
            font.pixelSize: 11
            elide: Text.ElideRight
        }

        Label {
            Layout.fillWidth: true
            text: computer.badges
            color: "#60A5FA"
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
