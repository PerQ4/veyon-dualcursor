import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Rectangle {
    id: sidebar
    color: Theme.window
    signal addComputerRequested()
    signal editComputerRequested()
    signal deleteComputerRequested()
    signal discoveryRequested()
    signal addRoomRequested()

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        Label {
            text: "Классы и компьютеры"
            color: Theme.title
            font.pixelSize: 16
            font.bold: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            ComboBox {
                id: roomCombo
                Layout.fillWidth: true
                model: backend.rooms
                textRole: "name"
                currentIndex: backend.currentRoomIndex
                onActivated: backend.currentRoomIndex = index
            }
            Button {
                text: "+"
                Layout.preferredWidth: 40
                onClicked: sidebar.addRoomRequested()
            }
        }

        TextField {
            Layout.fillWidth: true
            placeholderText: "Поиск компьютера..."
            onTextChanged: backend.setSearchText(text)
        }

        ListView {
            id: computerList
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: backend.computers
            spacing: 3

            delegate: Rectangle {
                width: computerList.width
                height: 40
                radius: 3
                color: modelData.selected ? Theme.highlight : "transparent"
                gradient: Gradient {
                    GradientStop { position: 0.0; color: modelData.selected ? "#6FA8F5" : "#00000000" }
                    GradientStop { position: 0.5; color: modelData.selected ? "#316AC5" : "#00000000" }
                    GradientStop { position: 1.0; color: modelData.selected ? "#1B4F9C" : "#00000000" }
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 8

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: modelData.online ? Theme.green : Theme.red
                    }
                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        color: modelData.selected ? Theme.highlightText : Theme.text
                        elide: Text.ElideRight
                        font.pixelSize: 13
                    }
                    Label {
                        text: modelData.online ? "online" : "offline"
                        color: modelData.selected ? Theme.highlightText : (modelData.online ? Theme.green : Theme.disabled)
                        font.pixelSize: 10
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    onClicked: backend.selectComputer(
                        modelData.id,
                        !!(mouse.modifiers & Qt.ControlModifier)
                    )
                    onDoubleClicked: backend.openRemote(modelData.id, false)
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button { text: "Все"; Layout.fillWidth: true; onClicked: backend.selectAll() }
            Button { text: "Сброс"; Layout.fillWidth: true; onClicked: backend.selectNone() }
            Button { text: "Онлайн"; Layout.fillWidth: true; onClicked: backend.selectOnline() }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Button { text: "Изменить"; Layout.fillWidth: true; onClicked: sidebar.editComputerRequested() }
            Button { text: "Удалить"; Layout.fillWidth: true; onClicked: sidebar.deleteComputerRequested() }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button {
                text: "Поиск LAN"
                Layout.fillWidth: true
                onClicked: sidebar.discoveryRequested()
            }
            Button {
                text: "+ ПК"
                Layout.fillWidth: true
                onClicked: sidebar.addComputerRequested()
            }
        }
    }
}
