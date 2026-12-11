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
    width: Math.min(440, Overlay.overlay ? Overlay.overlay.width - 32 : 440)
    height: Math.min(210, Overlay.overlay ? Overlay.overlay.height - 32 : 210)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8
        Label { text: "Название класса / кабинета:" }
        TextField {
            id: nameField
            Layout.fillWidth: true
            placeholderText: "Компьютерный класс №2"
        }
        Label {
            Layout.fillWidth: true
            text: "Новый класс появится в списке слева и станет доступен для выбора компьютеров."
            color: Theme.muted
            font.pixelSize: 11
            wrapMode: Text.WordWrap
        }
        Item { Layout.fillWidth: true; Layout.fillHeight: true }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: backend.addRoom(nameField.text)
    onOpened: nameField.text = ""
}
