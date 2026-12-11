import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "."
import "Theme.js" as Theme

ApplicationWindow {
    id: window
    width: 1400
    height: 880
    minimumWidth: 1400
    minimumHeight: 720
    visible: true
    title: "Veyon DualCursor 3.0 — Qt 6/QML"
    color: Theme.desktop
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    property string requestedDialog: ""

    onRequestedDialogChanged: {
        if (requestedDialog === "config") configDialog.open()
        else if (requestedDialog === "key") keyDialog.open()
        else if (requestedDialog === "discovery") discoveryDialog.open()
        else if (requestedDialog === "computer") openAddComputer()
        else if (requestedDialog === "files") fileDialog.open()
        else if (requestedDialog === "run") runDialog.open()
        else if (requestedDialog === "room") roomDialog.open()
        else if (requestedDialog === "power") powerMenu.open()
        else if (requestedDialog === "filepicker") {
            configDialog.open()
            configDialog.openFolderPicker()
        }
        else if (requestedDialog === "error") {
            errorDialog.text = "Тестовая ошибка: не удалось подключиться к ученику."
            errorDialog.open()
        }
        requestedDialog = ""
    }

    function openAddComputer() {
        computerDialog.editing = false
        computerDialog.computer = ({})
        computerDialog.open()
    }

    function openEditComputer() {
        if (!backend.selectedId)
            return
        computerDialog.editing = true
        computerDialog.computer = backend.selectedComputer
        computerDialog.open()
    }

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            spacing: 3

            ToolbarButton { text: "Мониторинг"; onClicked: backend.pollNow() }
            ToolbarButton { text: "Управление"; highlighted: true; onClicked: backend.openSelectedRemote(false) }
            ToolbarButton { text: "Просмотр"; onClicked: backend.openSelectedRemote(true) }

            ToolbarButton {
                text: "2-й курсор"
                checkable: true
                onToggled: backend.setTeacherCursor(checked)
            }
            ToolbarButton {
                id: demoButton
                text: "Демо"
                checkable: true
                onToggled: checked ? backend.startDemo(true) : backend.stopDemo()
            }

            Item { width: 4 }

            ToolbarButton {
                id: lockButton
                text: "Блокировка"
                checkable: true
                onToggled: backend.setLocked(checked)
            }
            ToolbarButton { text: "Сообщение"; onClicked: messageDialog.open() }
            ToolbarButton { text: "Запуск"; onClicked: runDialog.open() }
            ToolbarButton { text: "Файлы"; onClicked: fileDialog.open() }
            ToolbarButton { text: "Снимок"; onClicked: backend.takeScreenshot() }

            ToolbarButton {
                id: powerButton
                text: "Питание"
                onClicked: powerMenu.open()
            }
            ToolbarButton { text: "Ключ"; onClicked: keyDialog.open() }
            ToolbarButton { text: "Настройки"; onClicked: configDialog.open() }

            Item { Layout.fillWidth: true }
            Label {
                Layout.maximumWidth: 180
                text: backend.roomName
                color: Theme.title
                font.pixelSize: 13
                font.bold: true
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignRight
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            Layout.fillHeight: true
            Layout.preferredWidth: 320
            onAddComputerRequested: window.openAddComputer()
            onEditComputerRequested: window.openEditComputer()
            onDeleteComputerRequested: backend.removeComputer(backend.selectedId)
            onDiscoveryRequested: discoveryDialog.open()
            onAddRoomRequested: roomDialog.open()
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.background

            ScrollView {
                id: gridScroll
                anchors.fill: parent
                anchors.margins: 16
                clip: true

                Flow {
                    width: Math.max(0, gridScroll.availableWidth)
                    spacing: 14

                    Repeater {
                        model: backend.computers
                        delegate: ComputerCard {
                            computer: modelData
                            onOpenRemote: backend.openRemote(modelData.id, false)
                        }
                    }
                }
            }
        }
    }

    footer: Rectangle {
        height: 38
        color: Theme.surface
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            color: Theme.border
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 18

            Label { text: "Компьютеров: " + backend.totalCount; color: Theme.muted; font.pixelSize: 12 }
            Label { text: "Онлайн: " + backend.onlineCount; color: Theme.green; font.pixelSize: 12 }
            Label { text: "Выбрано: " + backend.selectedCount; color: Theme.title; font.pixelSize: 12 }
            Item { Layout.fillWidth: true }
            Label { text: backend.statusText; color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight }
            Label { text: "Qt 6 / QML"; color: Theme.title; font.pixelSize: 11; font.bold: true }
        }
    }

    Dialog {
        id: messageDialog
        title: "Сообщение ученикам"
        background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
        modal: true
        anchors.centerIn: parent
        width: 520

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            TextArea {
                id: messageArea
                Layout.fillWidth: true
                Layout.preferredHeight: 130
                placeholderText: "Введите текст сообщения..."
                wrapMode: TextArea.Wrap
            }
        }

        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: {
            backend.sendMessage(messageArea.text)
            messageArea.text = ""
        }
    }

    Dialog {
        id: errorDialog
        title: "Ошибка"
        background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
        modal: true
        anchors.centerIn: parent
        width: 480
        property string text: ""
        contentWidth: 440
        contentHeight: 84
        contentItem: Item {
            Label {
                anchors.fill: parent
                anchors.margins: 10
                text: errorDialog.text
                wrapMode: Text.WordWrap
                verticalAlignment: Text.AlignTop
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: Theme.fontSize
            }
        }
        standardButtons: Dialog.Ok
    }

    Menu {
        id: powerMenu
        parent: powerButton
        x: powerButton.width - width
        y: powerButton.height + 2
        MenuItem { text: "Заблокировать Windows"; onTriggered: backend.powerAction("lock_session") }
        MenuItem { text: "Выход из сеанса"; onTriggered: backend.powerAction("logout") }
        MenuItem { text: "Перезагрузить"; onTriggered: backend.powerAction("reboot") }
        MenuItem { text: "Выключить"; onTriggered: backend.powerAction("shutdown") }
    }

    Connections {
        target: backend
        function onError(message) {
            errorDialog.text = message && message.length ? message : "Неизвестная ошибка"
            errorDialog.open()
        }
        function onRemoteChanged() {
            demoButton.checked = backend.demoActive
        }
    }

    ConfigDialog { id: configDialog }
    KeyDialog { id: keyDialog }
    DiscoveryDialog { id: discoveryDialog }
    RoomDialog { id: roomDialog }
    ComputerDialog { id: computerDialog }
    FileTransferDialog { id: fileDialog }
    RunDialog { id: runDialog }
    RemoteWindow { id: remoteWindow }
}
