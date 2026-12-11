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
    width: Math.min(760, Overlay.overlay ? Overlay.overlay.width - 8 : 760)
    height: Math.min(680, Overlay.overlay ? Overlay.overlay.height - 8 : 680)

    property string mode: "open" // open | save | folder
    property var filters: []
    property string startPath: ""
    property string suggestedName: ""
    property string selectedPath: ""
    property string selectedName: ""

    signal acceptedPath(string path)

    function openPicker(path) {
        if (path)
            startPath = path
        folderModel.folder = backend.pathToUrl(startPath || backend.homePath())
        selectedPath = ""
        selectedName = ""
        fileList.currentIndex = -1
        nameField.text = suggestedName
        open()
    }

    function currentDir() {
        return backend.urlToPath(folderModel.folder)
    }

    function canAccept() {
        if (mode === "folder")
            return true
        if (mode === "save")
            return nameField.text.trim().length > 0
        return selectedPath !== ""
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
        } else {
            return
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
        anchors.margins: 14
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button {
                text: "↑"
                Layout.preferredWidth: 36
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
                Layout.preferredWidth: 88
                onClicked: folderModel.folder = backend.pathToUrl(pathField.text)
            }
            Button {
                text: "Домой"
                Layout.preferredWidth: 80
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
                    height: 32
                    radius: 2
                    color: fileList.currentIndex === index ? Theme.accentSoft : "transparent"

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 8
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
                            if (model.fileIsDir) {
                                picker.selectedPath = ""
                                picker.selectedName = ""
                            } else {
                                picker.selectedPath = model.filePath
                                picker.selectedName = model.fileName
                                if (picker.mode === "save")
                                    nameField.text = model.fileName
                            }
                        }
                        onDoubleClicked: {
                            if (model.fileIsDir) {
                                picker.selectedPath = ""
                                picker.selectedName = ""
                                fileList.currentIndex = -1
                                folderModel.folder = backend.pathToUrl(model.filePath)
                            } else {
                                picker.selectedPath = model.filePath
                                picker.selectedName = model.fileName
                                picker.acceptSelection()
                            }
                        }
                    }
                }
            }

            Label {
                anchors.centerIn: parent
                visible: fileList.count === 0
                text: mode === "folder" ? "В этой папке нет вложенных папок"
                                        : "В этой папке нет файлов"
                color: Theme.muted
                font.pixelSize: 12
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

    footer: Rectangle {
        implicitHeight: 48
        color: Theme.surfaceAlt
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            color: Theme.border
        }
        RowLayout {
            anchors.fill: parent
            anchors.margins: 9
            spacing: 8
            Item { Layout.fillWidth: true }
            Button {
                text: "Отмена"
                Layout.preferredWidth: 104
                Layout.preferredHeight: 30
                onClicked: picker.reject()
            }
            Button {
                text: picker.mode === "save" ? "Сохранить" : "Выбрать"
                Layout.preferredWidth: 104
                Layout.preferredHeight: 30
                highlighted: true
                enabled: picker.canAccept()
                onClicked: picker.acceptSelection()
            }
        }
    }
}
