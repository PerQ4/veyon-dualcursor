import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: fileDialog
    title: "Передача файлов"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(760, Overlay.overlay ? Overlay.overlay.width - 32 : 760)
    height: Math.min(600, Overlay.overlay ? Overlay.overlay.height - 32 : 600)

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
        anchors.margins: 14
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
                    Layout.fillWidth: true
                    text: "Файл будет отправлен выбранным или всем онлайн-ПК."
                    color: Theme.muted
                    wrapMode: Text.WordWrap
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 120
                    color: Theme.surfaceAlt
                    radius: 4
                    border.width: 1
                    border.color: Theme.border

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 8
                        width: Math.min(parent.width - 40, 360)
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            width: 46
                            height: 56
                            radius: 4
                            color: Theme.surface
                            border.width: 1
                            border.color: Theme.border
                            Rectangle {
                                anchors.right: parent.right
                                anchors.top: parent.top
                                width: 13
                                height: 13
                                color: Theme.surfaceAlt
                                border.width: 1
                                border.color: Theme.border
                            }
                            Label {
                                anchors.centerIn: parent
                                text: "ФАЙЛ"
                                color: Theme.muted
                                font.pixelSize: 8
                                font.bold: true
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: sendPath.text
                                  ? String(sendPath.text).split("/").pop()
                                  : "Файл не выбран"
                            color: Theme.text
                            font.pixelSize: 13
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideMiddle
                        }
                        Label {
                            Layout.fillWidth: true
                            text: sendPath.text
                                  ? sendPath.text
                                  : "Нажмите «Выбрать...» или укажите путь вручную"
                            color: Theme.muted
                            font.pixelSize: 11
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WrapAnywhere
                            elide: Text.ElideRight
                            maximumLineCount: 2
                        }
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
                        onClicked: sendFileDialog.openPicker(backend.homePath())
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Button {
                        text: "Отправить"
                        Layout.preferredWidth: 120
                        highlighted: true
                        enabled: sendPath.text.length > 0
                        onClicked: backend.pushFile(sendPath.text)
                    }
                    Item { Layout.fillWidth: true }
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

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: Theme.surface
                    border.width: 1
                    border.color: Theme.border
                    radius: 3

                    ListView {
                        id: remoteFileList
                        anchors.fill: parent
                        anchors.margins: 2
                        clip: true
                        model: backend.fileEntries
                        spacing: 1
                        delegate: Rectangle {
                            width: remoteFileList.width
                            height: 34
                            radius: 2
                            color: index % 2 ? Theme.window : Theme.surface
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 8
                                spacing: 8
                                Rectangle {
                                    width: 16
                                    height: 14
                                    radius: 2
                                    color: modelData.is_dir ? "#E8A200" : "#D6E4F7"
                                    border.width: 1
                                    border.color: modelData.is_dir ? "#A16207" : Theme.border
                                }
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

                    Label {
                        anchors.centerIn: parent
                        visible: backend.fileEntries.length === 0
                        width: parent.width - 40
                        text: "Список пуст.\nВыберите компьютер и нажмите «Обновить»."
                        color: Theme.muted
                        font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Button {
                        text: "Скачать выбранное"
                        enabled: backend.fileEntries.length > 0
                        onClicked: {
                            if (backend.fileEntries.length > 0)
                                backend.pullFile(fileDialog.targetId, backend.fileEntries[0].path)
                        }
                    }
                    Item { Layout.fillWidth: true }
                }
            }
        }
    }

    standardButtons: Dialog.Close

    FilePickerDialog {
        id: sendFileDialog
        mode: "open"
        onAcceptedPath: sendPath.text = path
    }
}
