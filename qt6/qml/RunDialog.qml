import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: runDialog
    title: "Запуск программы / URL"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(560, Overlay.overlay ? Overlay.overlay.width - 32 : 560)
    height: Math.min(285, Overlay.overlay ? Overlay.overlay.height - 32 : 285)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8

        Label {
            Layout.fillWidth: true
            text: "Команда выполнится на выбранных/всех онлайн-ПК."
            color: Theme.muted
            wrapMode: Text.WordWrap
        }

        Label { text: "Команда:"; color: Theme.text }
        TextField {
            id: commandField
            Layout.fillWidth: true
            placeholderText: "notepad.exe или https://example.com"
        }

        Label { text: "Быстрый шаблон:"; color: Theme.text }
        ComboBox {
            id: preset
            Layout.fillWidth: true
            model: [
                "— выберите шаблон —",
                "notepad.exe",
                "calc.exe",
                "mspaint.exe",
                "explorer.exe",
                "cmd.exe",
                "https://ru.wikipedia.org"
            ]
            onActivated: {
                if (index > 0) {
                    commandField.text = model[index]
                    urlCheck.checked = model[index].indexOf("http") === 0
                }
            }
        }

        CheckBox {
            id: urlCheck
            text: "Открыть как веб-ссылку"
        }

        Item { Layout.fillWidth: true; Layout.fillHeight: true }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.runCommand(commandField.text, urlCheck.checked)
}
