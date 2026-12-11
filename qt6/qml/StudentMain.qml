import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs

ApplicationWindow {
    id: window
    width: 680
    height: 820
    minimumWidth: 600
    minimumHeight: 700
    visible: true
    title: "Veyon DualCursor 3.0 — Ученик (Qt 6/QML)"
    color: "#0B1120"

    Material.theme: Material.Dark
    Material.accent: "#14B8A6"
    Material.primary: "#0F766E"
    Material.background: "#0B1120"
    Material.foreground: "#F8FAFC"

    onClosing: function(close) {
        if (backend.trayAvailable) {
            close.accepted = false
            window.hide()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Rectangle {
                width: 12
                height: 12
                radius: 6
                color: backend.sessionCount > 0 ? "#22C55E" : "#F59E0B"
            }
            Label {
                Layout.fillWidth: true
                text: backend.sessionCount > 0
                      ? "Агент ученика активен — учителей: " + backend.sessionCount
                      : "Агент ученика активен (порт " + backend.configMap.listen_port + ")"
                font.pixelSize: 15
                font.bold: true
                color: "#4ADE80"
            }
        }

        GroupBox {
            title: "Единый ключ подключения"
            Layout.fillWidth: true
            ColumnLayout {
                anchors.fill: parent
                spacing: 8
                Label {
                    text: "Вставьте ключ от учителя (VYN2...) или загрузите .vkey"
                    color: "#CBD5E1"
                    wrapMode: Text.WordWrap
                }
                RowLayout {
                    Layout.fillWidth: true
                    TextField {
                        id: keyField
                        Layout.fillWidth: true
                        placeholderText: "VYN2...."
                    }
                    Button {
                        text: "Файл .vkey"
                        onClicked: keyFileDialog.open()
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Button {
                        text: "Подключиться по ключу"
                        highlighted: true
                        onClicked: backend.applyKey(keyField.text)
                    }
                    Item { Layout.fillWidth: true }
                }
                Label {
                    Layout.fillWidth: true
                    text: "Активный ключ: " + backend.currentKey
                    color: "#64748B"
                    font.pixelSize: 10
                    elide: Text.ElideRight
                }
            }
        }

        GroupBox {
            title: "Сетевые адреса этого ПК"
            Layout.fillWidth: true
            ColumnLayout {
                anchors.fill: parent
                spacing: 6
                Repeater {
                    model: backend.ips
                    delegate: Label {
                        text: (modelData.virtual ? "• [вирт.] " : "• ") + modelData.ip + "  " + modelData.description
                        color: "#E2E8F0"
                        font.pixelSize: 12
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Button { text: "Обновить"; onClicked: backend.refreshIps() }
                    Button { text: "Копировать IP"; onClicked: backend.copyText(backend.primaryIp) }
                    Button { text: "Брандмауэр"; onClicked: backend.openFirewall() }
                }
            }
        }

        GroupBox {
            title: "Ручное подключение к учителю"
            Layout.fillWidth: true
            ColumnLayout {
                anchors.fill: parent
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "IP:" }
                    TextField {
                        id: hostField
                        Layout.fillWidth: true
                        text: backend.teacherHost
                        placeholderText: "192.168.1.10"
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "Порт:" }
                    SpinBox {
                        id: teacherPort
                        from: 1024
                        to: 65535
                        value: backend.teacherPort
                        Layout.fillWidth: true
                    }
                    CheckBox {
                        id: autoConnect
                        checked: backend.autoConnect
                        text: "Автоподключение"
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Button {
                        text: "Подключиться"
                        highlighted: true
                        onClicked: backend.connectManual(hostField.text, teacherPort.value, autoConnect.checked)
                    }
                    Button {
                        text: "Отключиться"
                        onClicked: backend.disconnectTeacher()
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: "Статус: " + backend.reverseStatus
                    color: "#FBBF24"
                    wrapMode: Text.WordWrap
                    font.pixelSize: 12
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            CheckBox {
                checked: backend.cursorEnabled
                text: "2-й курсор учителя"
                onToggled: backend.setCursorEnabled(checked)
            }
            Item { Layout.fillWidth: true }
            Button { text: "Настройки"; onClicked: settingsDialog.open() }
            Button { text: "Свернуть"; onClicked: window.hide() }
        }

        Label {
            Layout.fillWidth: true
            text: backend.statusText
            color: "#94A3B8"
            font.pixelSize: 11
            elide: Text.ElideRight
        }
    }

    Dialog {
        id: errorDialog
        title: "Ошибка"
        modal: true
        anchors.centerIn: parent
        width: 460
        property string text: ""
        ColumnLayout {
            anchors.fill: parent
            Label {
                text: errorDialog.text
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        standardButtons: Dialog.Ok
    }

    Connections {
        target: backend
        function onError(message) {
            errorDialog.text = message
            errorDialog.open()
        }
    }

    StudentSettingsDialog { id: settingsDialog }

    FileDialog {
        id: keyFileDialog
        title: "Загрузить .vkey"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Veyon Key Files (*.vkey)", "All Files (*)"]
        onAccepted: {
            if (backend.loadKeyFile(selectedFile))
                keyField.text = ""
        }
    }
}
