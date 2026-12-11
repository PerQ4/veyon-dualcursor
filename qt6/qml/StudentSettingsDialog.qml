import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Dialog {
    id: settingsDialog
    title: "Настройки ученика"
    background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 620
    height: 620
    property var draft: ({})

    onOpened: draft = backend.configMap

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        GridLayout {
            columns: 2
            columnSpacing: 10
            rowSpacing: 8
            Layout.fillWidth: true

            Label { text: "TCP порт агента:" }
            SpinBox { id: listenPort; from: 1024; to: 65535; value: Number(settingsDialog.draft.listen_port || 11100); Layout.fillWidth: true }

            Label { text: "UDP порт поиска:" }
            SpinBox { id: discoveryPort; from: 1024; to: 65535; value: Number(settingsDialog.draft.discovery_port || 11101); Layout.fillWidth: true }

            Label { text: "Общий ключ:" }
            TextField { id: authKey; text: settingsDialog.draft.auth_key || ""; Layout.fillWidth: true }
        }

        GroupBox {
            title: "Курсор учителя"
            Layout.fillWidth: true
            GridLayout {
                columns: 2
                anchors.fill: parent
                columnSpacing: 10
                rowSpacing: 6
                Label { text: "Цвет:" }
                TextField { id: colorField; text: settingsDialog.draft.cursor_color || "#FF4D2D"; Layout.fillWidth: true }
                Label { text: "Подпись:" }
                TextField { id: labelField; text: settingsDialog.draft.cursor_label || "Учитель"; Layout.fillWidth: true }
                Label { text: "Масштаб:" }
                SpinBox { id: sizeField; from: 70; to: 250; value: Math.round(Number(settingsDialog.draft.cursor_size || 1.25) * 100); Layout.fillWidth: true }
            }
            CheckBox { id: autoShow; checked: !!settingsDialog.draft.auto_show_cursor_on_connect; text: "Показывать при подключении" }
            CheckBox { id: ripple; checked: !!settingsDialog.draft.show_click_ripple; text: "Анимация клика" }
        }

        GroupBox {
            title: "Безопасность"
            Layout.fillWidth: true
            ColumnLayout {
                anchors.fill: parent
                CheckBox { id: emergency; checked: !!settingsDialog.draft.allow_emergency_unlock; text: "Аварийная разблокировка по PIN" }
                CheckBox { id: unlockOnDisconnect; checked: !!settingsDialog.draft.unlock_on_disconnect; text: "Снимать блокировку при потере связи" }
                RowLayout {
                    Label { text: "PIN:" }
                    TextField { id: pinField; text: settingsDialog.draft.emergency_unlock_pin || "0000"; Layout.fillWidth: true }
                }
            }
        }

        Label { text: "Папка файлов:"; color: "#94A3B8" }
        TextField { id: filesDir; text: settingsDialog.draft.student_files_dir || ""; Layout.fillWidth: true }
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
