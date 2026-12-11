import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Rectangle {
    id: sidebar
    color: "#0F172A"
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
            color: "#F8FAFC"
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
                radius: 6
                color: modelData.selected ? "#1E3A8A" : "transparent"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 8

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: modelData.online ? "#22C55E" : "#EF4444"
                    }
                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        color: "#E2E8F0"
                        elide: Text.ElideRight
                        font.pixelSize: 13
                    }
                    Label {
                        text: modelData.online ? "online" : "offline"
                        color: modelData.online ? "#4ADE80" : "#64748B"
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
