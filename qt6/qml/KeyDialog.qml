import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: keyDialog
    title: "Единый ключ подключения"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(720, Overlay.overlay ? Overlay.overlay.width - 32 : 720)
    height: Math.min(480, Overlay.overlay ? Overlay.overlay.height - 32 : 480)

    property string token: ""

    onOpened: token = backend.currentKey()

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        Label {
            Layout.fillWidth: true
            text: "Передайте ключ или файл .vkey ученикам. Ключ содержит пароль, IP учителя и порты."
            wrapMode: Text.WordWrap
            color: Theme.text
        }

        TextArea {
            id: tokenArea
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 110
            readOnly: true
            text: keyDialog.token
            wrapMode: TextArea.Wrap
            font.family: "Consolas"
            color: Theme.green
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Button {
                text: "Копировать"
                onClicked: backend.copyText(keyDialog.token)
            }
            Button {
                text: "Новый ключ"
                onClicked: keyDialog.token = backend.regenerateKey()
            }
            Button {
                text: "Сохранить .vkey"
                onClicked: saveKeyDialog.openPicker(backend.homePath())
            }
            Button {
                text: "Загрузить .vkey"
                onClicked: loadKeyDialog.openPicker(backend.homePath())
            }
            Item { Layout.fillWidth: true }
        }

        Label {
            Layout.fillWidth: true
            text: "Секретный идентификатор: " + backend.configMap.auth_key
            color: Theme.muted
            font.pixelSize: 11
            elide: Text.ElideRight
        }
    }

    standardButtons: Dialog.Close

    FilePickerDialog {
        id: saveKeyDialog
        mode: "save"
        suggestedName: "classroom.vkey"
        filters: ["*.vkey"]
        onAcceptedPath: backend.saveKeyFile(path)
    }

    FilePickerDialog {
        id: loadKeyDialog
        mode: "open"
        filters: ["*.vkey", "*"]
        onAcceptedPath: {
            if (backend.loadKeyFile(path))
                keyDialog.token = backend.currentKey()
        }
    }
}
