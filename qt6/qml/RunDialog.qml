import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Dialog {
    id: runDialog
    title: "Запуск программы / URL"
    background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 560
    height: 300

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Label {
            text: "Команда выполнится на выбранных/всех онлайн-ПК."
            color: "#94A3B8"
        }
        TextField {
            id: commandField
            Layout.fillWidth: true
            placeholderText: "notepad.exe или https://example.com"
        }
        CheckBox {
            id: urlCheck
            text: "Открыть как веб-ссылку"
        }
        ComboBox {
            id: preset
            Layout.fillWidth: true
            model: [
                "— шаблон —",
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
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.runCommand(commandField.text, urlCheck.checked)
}
