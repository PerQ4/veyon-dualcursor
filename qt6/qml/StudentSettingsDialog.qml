import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: settingsDialog
    title: "Настройки ученика"
    modal: true
    anchors.centerIn: parent
    width: Math.min(640, Overlay.overlay ? Overlay.overlay.width - 24 : 640)
    height: Math.min(624, Overlay.overlay ? Overlay.overlay.height - 16 : 624)
    background: Rectangle { color: Theme.face; border.color: Theme.dark; border.width: 1 }
    property var draft: ({})
    property var folderTarget: null

    onOpened: draft = backend.configMap

    function openFolderPicker() {
        folderTarget = filesDir
        folderPicker.openPicker(filesDir.text)
    }

    ScrollView {
        anchors.fill: parent
        anchors.margins: 14
        clip: true
        ScrollBar.vertical.policy: ScrollBar.AsNeeded

        ColumnLayout {
            width: settingsDialog.width - 64
            spacing: 8

            Label {
                text: "Сеть"
                color: Theme.title
                font.bold: true
            }

            GridLayout {
                columns: 2
                Layout.fillWidth: true
                columnSpacing: 10
                rowSpacing: 8

                Label { text: "TCP порт агента:" }
                SpinBox { id: listenPort; from: 1024; to: 65535; value: Number(settingsDialog.draft.listen_port || 11100); Layout.fillWidth: true }

                Label { text: "UDP порт поиска:" }
                SpinBox { id: discoveryPort; from: 1024; to: 65535; value: Number(settingsDialog.draft.discovery_port || 11101); Layout.fillWidth: true }

                Label { text: "Общий ключ:" }
                TextField { id: authKey; text: settingsDialog.draft.auth_key || ""; Layout.fillWidth: true }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.muted }

            Label {
                text: "Курсор учителя"
                color: Theme.title
                font.bold: true
            }

            GridLayout {
                columns: 2
                Layout.fillWidth: true
                columnSpacing: 10
                rowSpacing: 8

                Label { text: "Цвет:" }
                TextField { id: colorField; text: settingsDialog.draft.cursor_color || "#FF4D2D"; Layout.fillWidth: true }

                Label { text: "Подпись:" }
                TextField { id: labelField; text: settingsDialog.draft.cursor_label || "Учитель"; Layout.fillWidth: true }

                Label { text: "Масштаб:" }
                SpinBox { id: sizeField; from: 70; to: 250; value: Math.round(Number(settingsDialog.draft.cursor_size || 1.25) * 100); Layout.fillWidth: true }
            }

            CheckBox { id: autoShow; checked: !!settingsDialog.draft.auto_show_cursor_on_connect; text: "Показывать при подключении" }
            CheckBox { id: ripple; checked: !!settingsDialog.draft.show_click_ripple; text: "Анимация клика" }

            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.muted }

            Label {
                text: "Безопасность"
                color: Theme.title
                font.bold: true
            }

            CheckBox { id: emergency; checked: !!settingsDialog.draft.allow_emergency_unlock; text: "Аварийная разблокировка по PIN" }
            CheckBox { id: unlockOnDisconnect; checked: !!settingsDialog.draft.unlock_on_disconnect; text: "Снимать блокировку при потере связи" }

            RowLayout {
                Layout.fillWidth: true
                Label { text: "PIN:" }
                TextField { id: pinField; text: settingsDialog.draft.emergency_unlock_pin || "0000"; Layout.fillWidth: true }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.muted }

            Label {
                text: "Папка для файлов:"
                color: Theme.text
            }
            RowLayout {
                Layout.fillWidth: true
                TextField { id: filesDir; text: settingsDialog.draft.student_files_dir || ""; Layout.fillWidth: true }
                Button {
                    text: "Обзор..."
                    onClicked: {
                        settingsDialog.folderTarget = filesDir
                        folderPicker.openPicker(filesDir.text)
                    }
                }
            }

            Item { Layout.fillWidth: true; Layout.preferredHeight: 4 }
        }
    }

    FilePickerDialog {
        id: folderPicker
        mode: "folder"
        onAcceptedPath: {
            if (settingsDialog.folderTarget)
                settingsDialog.folderTarget.text = path
        }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.saveConfig({
        "listen_port": listenPort.value,
        "discovery_port": discoveryPort.value,
        "auth_key": authKey.text,
        "cursor_color": colorField.text,
        "cursor_label": labelField.text,
        "cursor_size": sizeField.value / 100,
        "auto_show_cursor_on_connect": autoShow.checked,
        "show_click_ripple": ripple.checked,
        "allow_emergency_unlock": emergency.checked,
        "unlock_on_disconnect": unlockOnDisconnect.checked,
        "emergency_unlock_pin": pinField.text,
        "student_files_dir": filesDir.text
    })
}
