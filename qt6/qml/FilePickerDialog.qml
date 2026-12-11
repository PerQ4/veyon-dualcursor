import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt.labs.folderlistmodel
import "Theme.js" as Theme
import "."

Dialog {
    id: picker
    title: mode === "save" ? "Сохранить файл" : (mode === "folder" ? "Выбрать папку" : "Открыть файл")
    modal: true
    anchors.centerIn: parent
    width: 760
    height: 620

    property string mode: "open" // open | save | folder
    property var filters: []
    property string startPath: ""
    property string suggestedName: ""
    property string selectedPath: ""

    signal acceptedPath(string path)

    function openPicker(path) {
        if (path)
            startPath = path
        folderModel.folder = backend.pathToUrl(startPath || backend.homePath())
        selectedPath = ""
        nameField.text = suggestedName
        open()
    }

    function currentDir() {
        return backend.urlToPath(folderModel.folder)
    }

    function acceptSelection() {
        if (mode === "folder") {
            acceptedPath(selectedPath || currentDir())
        } else if (mode === "save") {
            if (!nameField.text.trim())
                return
            acceptedPath(backend.joinPath(currentDir(), nameField.text.trim()))
        } else if (selectedPath) {
            acceptedPath(selectedPath)
        }
        accept()
    }

    FolderListModel {
        id: folderModel
        folder: backend.pathToUrl(backend.homePath())
        showDirs: true
        showFiles: picker.mode !== "folder"
        showHidden: false
        nameFilters: picker.filters
        sortField: FolderListModel.Name
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button {
                text: "↑"
                enabled: folderModel.parentFolder.toString() !== folderModel.folder.toString()
                onClicked: folderModel.folder = folderModel.parentFolder
            }
            TextField {
                id: pathField
                Layout.fillWidth: true
                text: backend.urlToPath(folderModel.folder)
                onAccepted: folderModel.folder = backend.pathToUrl(pathField.text)
            }
            Button {
                text: "Перейти"
                onClicked: folderModel.folder = backend.pathToUrl(pathField.text)
            }
            Button {
                text: "Домой"
                onClicked: folderModel.folder = backend.pathToUrl(backend.homePath())
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.surface
            border.width: 1
            border.color: Theme.border
            radius: 3

            ListView {
                id: fileList
                anchors.fill: parent
                anchors.margins: 2
                clip: true
                model: folderModel
                spacing: 1

                delegate: Rectangle {
                    width: fileList.width
                    height: 30
                    radius: 2
                    color: fileList.currentIndex === index ? Theme.accentSoft : "transparent"

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 6
                        anchors.rightMargin: 6
                        spacing: 8

                        Rectangle {
                            width: 16
                            height: 14
                            radius: 2
                            color: model.fileIsDir ? "#E8A200" : "#D6E4F7"
                            border.width: 1
                            border.color: model.fileIsDir ? "#A16207" : Theme.border
                        }
                        Label {
                            Layout.fillWidth: true
                            text: model.fileName
                            color: Theme.text
                            elide: Text.ElideRight
                            font.pixelSize: Theme.fontSize
                        }
                        Label {
                            visible: !model.fileIsDir
                            text: Math.max(1, Math.round(model.fileSize / 1024)) + " KiB"
                            color: Theme.muted
                            font.pixelSize: 10
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            fileList.currentIndex = index
                            picker.selectedPath = model.filePath
                        }
                        onDoubleClicked: {
                            if (model.fileIsDir) {
                                picker.selectedPath = ""
                                folderModel.folder = backend.pathToUrl(model.filePath)
                            } else {
                                picker.selectedPath = model.filePath
                                picker.acceptSelection()
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            visible: picker.mode === "save"
            Layout.fillWidth: true
            Label { text: "Имя файла:" }
            TextField {
                id: nameField
                Layout.fillWidth: true
                placeholderText: "classroom.vkey"
            }
        }
    }

    footer: RowLayout {
        spacing: 8
        Item { Layout.fillWidth: true }
        Button {
            text: "Отмена"
            onClicked: picker.reject()
        }
        Button {
            text: picker.mode === "save" ? "Сохранить" : "Выбрать"
            highlighted: true
            onClicked: picker.acceptSelection()
        }
    }
}
