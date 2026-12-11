import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtQuick.Dialogs

Dialog {
    id: keyDialog
    title: "Единый ключ подключения"
    background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 720
    height: 480

    property string token: ""

    onOpened: token = backend.currentKey()

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Label {
            Layout.fillWidth: true
            text: "Передайте ключ или файл .vkey ученикам. Ключ содержит пароль, IP учителя и порты."
            wrapMode: Text.WordWrap
            color: "#CBD5E1"
        }

        TextArea {
            id: tokenArea
            Layout.fillWidth: true
            Layout.preferredHeight: 110
            readOnly: true
            text: keyDialog.token
            wrapMode: TextArea.Wrap
            font.family: "Consolas"
            color: "#4ADE80"
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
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
                onClicked: saveKeyDialog.open()
            }
            Button {
                text: "Загрузить .vkey"
                onClicked: loadKeyDialog.open()
            }
            Item { Layout.fillWidth: true }
        }

        Label {
            Layout.fillWidth: true
            text: "Секретный идентификатор: " + backend.configMap.auth_key
            color: "#94A3B8"
            font.pixelSize: 11
            elide: Text.ElideRight
        }
    }

    standardButtons: Dialog.Close

    FileDialog {
        id: saveKeyDialog
        title: "Сохранить ключ"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "vkey"
        nameFilters: ["Veyon Key Files (*.vkey)"]
        onAccepted: backend.saveKeyFile(selectedFile)
    }

    FileDialog {
        id: loadKeyDialog
        title: "Загрузить ключ"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Veyon Key Files (*.vkey)", "All Files (*)"]
        onAccepted: {
            if (backend.loadKeyFile(selectedFile))
                keyDialog.token = backend.currentKey()
        }
    }
}
