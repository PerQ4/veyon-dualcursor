import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: configDialog
    title: "Конфигуратор — Qt 6/QML"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(760, Overlay.overlay ? Overlay.overlay.width - 32 : 760)
    height: Math.min(680, Overlay.overlay ? Overlay.overlay.height - 32 : 680)
    property var draft: ({})
    property var folderTarget: null

    header: Rectangle {
        height: 30
        color: Theme.title
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0058EE" }
            GradientStop { position: 0.55; color: "#2E6BC4" }
            GradientStop { position: 1.0; color: "#3A6EA5" }
        }
        Label {
            anchors.fill: parent
            anchors.leftMargin: 6
            text: configDialog.title
            color: Theme.titleText
            font.family: Theme.font
            font.pixelSize: Theme.fontSize
            font.bold: true
            verticalAlignment: Text.AlignVCenter
        }
    }

    onOpened: draft = backend.configMap

    function openFolderPicker() {
        folderTarget = shotsDir
        folderPicker.openPicker(shotsDir.text)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8

        TabBar {
            id: tabs
            Layout.fillWidth: true
            TabButton { text: "Сеть и видео" }
            TabButton { text: "Курсор" }
            TabButton { text: "Безопасность" }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabs.currentIndex

            ScrollView {
                clip: true
                ColumnLayout {
                    width: configDialog.width - 66
                    spacing: 10

                    GridLayout {
                        columns: 2
                        columnSpacing: 12
                        rowSpacing: 8
                        Layout.fillWidth: true

                        Label { text: "TCP порт агента:" }
                        SpinBox { id: listenPort; from: 1024; to: 65535; value: Number(configDialog.draft.listen_port || 11100); Layout.fillWidth: true }

                        Label { text: "UDP порт поиска:" }
                        SpinBox { id: discoveryPort; from: 1024; to: 65535; value: Number(configDialog.draft.discovery_port || 11101); Layout.fillWidth: true }

                        Label { text: "Порт обратного подключения:" }
                        SpinBox { id: reversePort; from: 1024; to: 65535; value: Number(configDialog.draft.reverse_port || 11102); Layout.fillWidth: true }

                        Label { text: "Качество JPEG:" }
                        SpinBox { id: quality; from: 25; to: 95; value: Number(configDialog.draft.jpeg_quality || 72); Layout.fillWidth: true }

                        Label { text: "FPS управления:" }
                        SpinBox { id: remoteFps; from: 5; to: 40; value: Number(configDialog.draft.remote_fps || 24); Layout.fillWidth: true }

                        Label { text: "Ширина потока (px):" }
                        SpinBox { id: remoteWidth; from: 640; to: 3840; stepSize: 160; value: Number(configDialog.draft.remote_max_width || 1280); Layout.fillWidth: true }

                        Label { text: "FPS демонстрации:" }
                        SpinBox { id: demoFps; from: 2; to: 30; value: Number(configDialog.draft.demo_fps || 15); Layout.fillWidth: true }
                    }

                    Label { text: "Общий ключ доступа:"; color: Theme.muted }
                    TextField { id: authKey; text: configDialog.draft.auth_key || ""; Layout.fillWidth: true }

                    Label { text: "Папка скриншотов:"; color: Theme.muted }
                    RowLayout {
                        Layout.fillWidth: true
                        TextField { id: shotsDir; text: configDialog.draft.screenshots_dir || ""; Layout.fillWidth: true }
                        Button {
                            text: "Обзор..."
                            onClicked: {
                                configDialog.folderTarget = shotsDir
                                folderPicker.openPicker(shotsDir.text)
                            }
                        }
                    }

                    Label { text: "Папка для принятых файлов:"; color: Theme.muted }
                    RowLayout {
                        Layout.fillWidth: true
                        TextField { id: filesDir; text: configDialog.draft.student_files_dir || ""; Layout.fillWidth: true }
                        Button {
                            text: "Обзор..."
                            onClicked: {
                                configDialog.folderTarget = filesDir
                                folderPicker.openPicker(filesDir.text)
                            }
                        }
                    }
                }
            }

            ScrollView {
                clip: true
                ColumnLayout {
                    width: configDialog.width - 66
                    spacing: 10

                    GridLayout {
                        columns: 2
                        columnSpacing: 12
                        rowSpacing: 8
                        Layout.fillWidth: true

                        Label { text: "Цвет курсора:" }
                        TextField { id: cursorColor; text: configDialog.draft.cursor_color || "#FF4D2D"; Layout.fillWidth: true }

                        Label { text: "Подпись:" }
                        TextField { id: cursorLabel; text: configDialog.draft.cursor_label || "Учитель"; Layout.fillWidth: true }

                        Label { text: "Масштаб:" }
                        SpinBox { id: cursorSize; from: 70; to: 250; value: Math.round(Number(configDialog.draft.cursor_size || 1.25) * 100); Layout.fillWidth: true }
                    }

                    CheckBox { id: autoCursor; checked: !!configDialog.draft.auto_show_cursor_on_connect; text: "Показывать курсор при подключении" }
                    CheckBox { id: ripple; checked: !!configDialog.draft.show_click_ripple; text: "Анимация клика" }
                    CheckBox { id: restoreFocus; checked: !!configDialog.draft.restore_student_focus; text: "Возвращать фокус ученику" }
                }
            }

            ScrollView {
                clip: true
                ColumnLayout {
                    width: configDialog.width - 66
                    spacing: 10

                    CheckBox { id: safePower; checked: !!configDialog.draft.safe_power_localhost; text: "Защита питания localhost" }
                    CheckBox { id: emergency; checked: !!configDialog.draft.allow_emergency_unlock; text: "Разрешить аварийную разблокировку" }
                    CheckBox { id: unlockOnDisconnect; checked: !!configDialog.draft.unlock_on_disconnect; text: "Снимать блокировку при потере связи" }

                    Label { text: "PIN разблокировки:"; color: Theme.muted }
                    TextField { id: pin; text: configDialog.draft.emergency_unlock_pin || "0000"; Layout.fillWidth: true }
                }
            }
        }

        Label {
            Layout.fillWidth: true
            text: "Изменения вступают в силу после нажатия «OK»."
            color: Theme.muted
            font.pixelSize: 11
        }
    }

    FilePickerDialog {
        id: folderPicker
        mode: "folder"
        onAcceptedPath: {
            if (configDialog.folderTarget)
                configDialog.folderTarget.text = path
        }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.saveConfig({
        "listen_port": listenPort.value,
        "discovery_port": discoveryPort.value,
        "reverse_port": reversePort.value,
        "jpeg_quality": quality.value,
        "remote_fps": remoteFps.value,
        "remote_max_width": remoteWidth.value,
        "demo_fps": demoFps.value,
        "auth_key": authKey.text,
        "screenshots_dir": shotsDir.text,
        "student_files_dir": filesDir.text,
        "cursor_color": cursorColor.text,
        "cursor_label": cursorLabel.text,
        "cursor_size": cursorSize.value / 100,
        "auto_show_cursor_on_connect": autoCursor.checked,
        "show_click_ripple": ripple.checked,
        "restore_student_focus": restoreFocus.checked,
        "safe_power_localhost": safePower.checked,
        "allow_emergency_unlock": emergency.checked,
        "unlock_on_disconnect": unlockOnDisconnect.checked,
        "emergency_unlock_pin": pin.text
    })
}
