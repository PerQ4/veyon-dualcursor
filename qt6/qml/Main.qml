import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    width: 1400
    height: 880
    minimumWidth: 1050
    minimumHeight: 680
    visible: true
    title: "Veyon DualCursor — Qt 6/QML"
    color: "#0B1120"

    Material.theme: Material.Dark
    Material.accent: "#3B82F6"
    Material.primary: "#2563EB"
    Material.background: "#0B1120"
    Material.foreground: "#F8FAFC"

    property string messageText: ""

    header: ToolBar {
        Material.background: "#111827"
        RowLayout {
            anchors.fill: parent
            spacing: 6

            Button { text: "Мониторинг"; onClicked: backend.pollNow() }
            Button { text: "Управление"; highlighted: true; onClicked: backend.openSelectedRemote(false) }
            Button { text: "Просмотр"; onClicked: backend.openSelectedRemote(true) }

            Item { width: 8 }

            Button {
                text: "Блокировка"
                checkable: true
                onToggled: backend.setLocked(checked)
            }
            Button {
                text: "Сообщение"
                onClicked: messageDialog.open()
            }
            Button {
                text: "Снимок"
                onClicked: backend.takeScreenshot()
            }
            Button {
                text: "Настройки"
                onClicked: backend.setStatus("Конфигуратор Qt 6/QML — следующий этап")
            }

            Item { Layout.fillWidth: true }
            Label {
                text: backend.roomName
                color: "#93C5FD"
                font.pixelSize: 13
                font.bold: true
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            Layout.fillHeight: true
            Layout.preferredWidth: 320
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#0B1120"

            ScrollView {
                id: gridScroll
                anchors.fill: parent
                anchors.margins: 16
                clip: true

                Flow {
                    width: Math.max(0, gridScroll.availableWidth)
                    spacing: 14

                    Repeater {
                        model: backend.computers
                        delegate: ComputerCard {
                            computer: modelData
                            onOpenRemote: backend.openRemote(modelData.id, false)
                        }
                    }
                }
            }
        }
    }

    footer: Rectangle {
        height: 36
        color: "#111827"
        border.color: "#1E293B"

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 18

            Label {
                text: "Компьютеров: " + backend.totalCount
                color: "#94A3B8"
                font.pixelSize: 12
            }
            Label {
                text: "Онлайн: " + backend.onlineCount
                color: "#4ADE80"
                font.pixelSize: 12
            }
            Label {
                text: "Выбрано: " + backend.selectedCount
                color: "#93C5FD"
                font.pixelSize: 12
            }
            Item { Layout.fillWidth: true }
            Label {
                text: backend.statusText
                color: "#94A3B8"
                font.pixelSize: 12
                elide: Text.ElideRight
            }
            Label {
                text: "Qt 6 / QML"
                color: "#60A5FA"
                font.pixelSize: 11
                font.bold: true
            }
        }
    }

    Dialog {
        id: messageDialog
        title: "Сообщение ученикам"
        modal: true
        anchors.centerIn: parent
        width: 520

        ColumnLayout {
            anchors.fill: parent
            TextArea {
                id: messageArea
                Layout.fillWidth: true
                Layout.preferredHeight: 130
                placeholderText: "Введите текст сообщения..."
                wrapMode: TextArea.Wrap
            }
        }

        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: {
            backend.sendMessage(messageArea.text)
            messageArea.text = ""
        }
    }

    RemoteWindow {
        id: remoteWindow
    }
}
