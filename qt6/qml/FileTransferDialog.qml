import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Theme.js" as Theme
import "."

Dialog {
    id: fileDialog
    title: "Передача файлов"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 760
    height: 600

    property string targetId: ""
    property int progressDone: 0
    property int progressTotal: 0
    property string progressDirection: ""

    Connections {
        target: backend
        function onFileProgress(cid, direction, done, total) {
            fileDialog.progressDirection = direction
            fileDialog.progressDone = done
            fileDialog.progressTotal = total
        }
        function onFileListChanged() {
            // fileEntries is bound directly
        }
        function onFileDone(cid, path, error) {
            fileDialog.progressDone = 0
            fileDialog.progressTotal = 0
            fileDialog.progressDirection = ""
        }
    }

    onOpened: {
        if (!targetId && backend.computers.length > 0)
            targetId = backend.computers[0].id
        if (targetId)
            backend.requestFileList(targetId, "")
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        TabBar {
            id: tabs
            Layout.fillWidth: true
            TabButton { text: "Отправить ученикам" }
            TabButton { text: "Забрать у ученика" }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabs.currentIndex

            ColumnLayout {
                spacing: 10
                Label {
                    text: "Файл будет отправлен выбранным или всем онлайн-ПК."
                    color: Theme.muted
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 96
                    color: Theme.surfaceAlt
                    radius: 4
                    border.width: 1
                    border.color: Theme.border
                    Label {
                        anchors.centerIn: parent
                        text: "Выберите файл для отправки\nили укажите путь вручную"
                        color: Theme.muted
                        horizontalAlignment: Text.AlignHCenter
                        font.pixelSize: 12
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    TextField {
                        id: sendPath
                        Layout.fillWidth: true
                        placeholderText: "Путь к файлу"
                    }
                    Button {
                        text: "Выбрать..."
                        onClicked: sendFileDialog.open()
                    }
                }
                Button {
                    text: "Отправить"
                    highlighted: true
                    onClicked: backend.pushFile(sendPath.text)
                }
                ProgressBar {
                    Layout.fillWidth: true
                    from: 0
                    to: Math.max(1, progressTotal)
                    value: progressDone
                    visible: progressTotal > 0
                }
                Label {
                    visible: progressTotal > 0
                    text: (progressDirection === "push" ? "Отправка: " : "Загрузка: ")
                          + Math.round(progressDone / 1024) + " / "
                          + Math.round(progressTotal / 1024) + " KiB"
                    color: Theme.title
                }
            }

            ColumnLayout {
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox {
                        id: targetCombo
                        Layout.fillWidth: true
                        model: backend.computers
                        textRole: "name"
                        onActivated: {
                            fileDialog.targetId = model[index].id
                            backend.requestFileList(fileDialog.targetId, "")
                        }
                    }
                    Button {
                        text: "Обновить"
                        onClicked: backend.requestFileList(fileDialog.targetId, "")
                    }
                }
                TextField {
                    Layout.fillWidth: true
                    text: backend.filePath
                    placeholderText: "Путь на ПК ученика"
                    onAccepted: backend.requestFileList(fileDialog.targetId, text)
                }
                Label {
                    Layout.fillWidth: true
                    visible: backend.fileEntries.length === 0
                    text: "Список пуст. Выберите компьютер и нажмите «Обновить»."
                    color: Theme.muted
                    font.pixelSize: 12
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: backend.fileEntries
                    spacing: 2
                    delegate: Rectangle {
                        width: ListView.view.width
                        height: 34
                        color: index % 2 ? Theme.window : Theme.face
                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 6
                            Label {
                                Layout.fillWidth: true
                                text: modelData.name
                                color: Theme.text
                                elide: Text.ElideRight
                            }
                            Label {
                                text: modelData.is_dir ? "папка" : Math.round(modelData.size / 1024) + " KiB"
                                color: Theme.muted
                                font.pixelSize: 11
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onDoubleClicked: {
                                if (modelData.is_dir)
                                    backend.requestFileList(fileDialog.targetId, modelData.path)
                                else
                                    backend.pullFile(fileDialog.targetId, modelData.path)
                            }
                        }
                    }
                }
                Button {
                    text: "Скачать выбранное"
                    onClicked: {
                        if (backend.fileEntries.length > 0)
                            backend.pullFile(fileDialog.targetId, backend.fileEntries[0].path)
                    }
                }
            }
        }
    }

    standardButtons: Dialog.Close

    FileDialog {
        id: sendFileDialog
        title: "Выбрать файл"
        fileMode: FileDialog.OpenFile
        onAccepted: sendPath.text = selectedFile
    }
}
