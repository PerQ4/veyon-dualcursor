import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: roomDialog
    title: "Новый класс"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 420
    height: 190

    ColumnLayout {
        anchors.fill: parent
        spacing: 10
        Label { text: "Название класса / кабинета:" }
        TextField {
            id: nameField
            Layout.fillWidth: true
            placeholderText: "Компьютерный класс №2"
        }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.addRoom(nameField.text)
    onOpened: nameField.text = ""
}
