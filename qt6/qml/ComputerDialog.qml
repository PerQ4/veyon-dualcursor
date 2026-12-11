import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: computerDialog
    title: editing ? "Редактировать компьютер" : "Добавить компьютер"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(520, Overlay.overlay ? Overlay.overlay.width - 32 : 520)
    height: Math.min(340, Overlay.overlay ? Overlay.overlay.height - 32 : 340)

    property bool editing: false
    property var computer: ({})

    onOpened: {
        nameField.text = computer.name || ""
        hostField.text = computer.host || ""
        portField.value = Number(computer.port || 11100)
        macField.text = computer.mac || ""
        notesField.text = computer.notes || ""
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        GridLayout {
            columns: 2
            Layout.fillWidth: true
            columnSpacing: 10
            rowSpacing: 8

            Label { text: "Имя:" }
            TextField { id: nameField; Layout.fillWidth: true; placeholderText: "PC-01" }

            Label { text: "IP / Hostname:" }
            TextField { id: hostField; Layout.fillWidth: true; placeholderText: "192.168.1.20" }

            Label { text: "Порт:" }
            SpinBox { id: portField; from: 1024; to: 65535; Layout.fillWidth: true }

            Label { text: "MAC:" }
            TextField { id: macField; Layout.fillWidth: true; placeholderText: "AA:BB:CC:DD:EE:FF" }

            Label { text: "Заметки:" }
            TextField { id: notesField; Layout.fillWidth: true }
        }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: {
        var data = {
            "name": nameField.text,
            "host": hostField.text,
            "port": portField.value,
            "mac": macField.text,
            "notes": notesField.text
        }
        if (editing)
            backend.updateComputer(computer.id, data)
        else
            backend.addComputer(data)
    }
}
