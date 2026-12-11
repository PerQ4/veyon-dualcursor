import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "Theme.js" as Theme
import "."

ApplicationWindow {
    id: window
    width: 680
    height: 640
    minimumWidth: 600
    minimumHeight: 520
    visible: true
    title: "Veyon DualCursor 3.0 — Ученик (Qt 6/QML)"
    color: Theme.background
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    property string requestedDialog: ""
    onRequestedDialogChanged: {
        if (requestedDialog === "settings")
            settingsDialog.open()
        else if (requestedDialog === "filepicker") {
            settingsDialog.open()
            settingsDialog.openFolderPicker()
        }
        else if (requestedDialog === "error") {
            errorDialog.text = "Тестовая ошибка: не удалось подключиться к учителю."
            errorDialog.open()
        }
        requestedDialog = ""
    }

    footer: Rectangle {
        height: 26
        color: Theme.surface
        Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; height: 1; color: Theme.border }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 8
            Label { text: "Veyon Student 3.0"; color: Theme.muted; font.pixelSize: 10 }
            Item { Layout.fillWidth: true }
            Label { text: "Qt 6 / QML"; color: Theme.title; font.pixelSize: 10; font.bold: true }
        }
    }

    onClosing: function(close) {
        if (backend.trayAvailable) {
            close.accepted = false
            window.hide()
        }
    }

    ScrollView {
        anchors.fill: parent
        anchors.margins: 18
        clip: true
        ScrollBar.vertical.policy: ScrollBar.AsNeeded

        ColumnLayout {
            width: window.width - 36
            spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Rectangle {
                width: 12
                height: 12
                radius: 6
                color: backend.sessionCount > 0 ? Theme.green : "#F59E0B"
            }
            Label {
                Layout.fillWidth: true
                text: backend.sessionCount > 0
                      ? "Агент ученика активен — учителей: " + backend.sessionCount
                      : "Агент ученика активен (порт " + backend.configMap.listen_port + ")"
                font.pixelSize: 15
                font.bold: true
                color: Theme.green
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
                    color: Theme.text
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
                        onClicked: keyFileDialog.openPicker(backend.homePath())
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
                    color: Theme.disabled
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
                        color: Theme.text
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
                    color: Theme.olive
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
            color: Theme.muted
            font.pixelSize: 11
            elide: Text.ElideRight
        }
        }
    }

    Dialog {
        id: errorDialog
        title: "Ошибка"
        modal: true
        anchors.centerIn: parent
        width: 460
        property string text: ""
        contentWidth: 420
        contentHeight: 84
        contentItem: Item {
            Label {
                anchors.fill: parent
                anchors.margins: 10
                text: errorDialog.text
                wrapMode: Text.WordWrap
                verticalAlignment: Text.AlignTop
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: Theme.fontSize
            }
        }
        standardButtons: Dialog.Ok
    }

    Connections {
        target: backend
        function onError(message) {
            errorDialog.text = message && message.length ? message : "Неизвестная ошибка"
            errorDialog.open()
        }
    }

    StudentSettingsDialog { id: settingsDialog }

    FilePickerDialog {
        id: keyFileDialog
        mode: "open"
        filters: ["*.vkey", "*"]
        onAcceptedPath: {
            if (backend.loadKeyFile(path))
                keyField.text = ""
        }
    }
}
