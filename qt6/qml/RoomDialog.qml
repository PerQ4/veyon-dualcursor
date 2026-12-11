import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Dialog {
    id: roomDialog
    title: "Новый класс"
    background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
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
