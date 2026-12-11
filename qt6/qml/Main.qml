import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    width: 1400
    height: 880
    minimumWidth: 1100
    minimumHeight: 700
    visible: true
    title: "Veyon DualCursor 3.0 — Qt 6/QML"
    color: "#0B1120"

    Material.theme: Material.Dark
    Material.accent: "#3B82F6"
    Material.primary: "#2563EB"
    Material.background: "#0B1120"
    Material.foreground: "#F8FAFC"

    property string requestedDialog: ""

    onRequestedDialogChanged: {
        if (requestedDialog === "config") configDialog.open()
        else if (requestedDialog === "key") keyDialog.open()
        else if (requestedDialog === "discovery") discoveryDialog.open()
        else if (requestedDialog === "computer") openAddComputer()
        else if (requestedDialog === "files") fileDialog.open()
        else if (requestedDialog === "run") runDialog.open()
        else if (requestedDialog === "room") roomDialog.open()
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
        Material.background: "#111827"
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
                text: backend.roomName
                color: "#93C5FD"
                font.pixelSize: 13
                font.bold: true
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
            color: "#0B1120"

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
        height: 36
        color: "#111827"
        border.color: "#1E293B"

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 18

            Label { text: "Компьютеров: " + backend.totalCount; color: "#94A3B8"; font.pixelSize: 12 }
            Label { text: "Онлайн: " + backend.onlineCount; color: "#4ADE80"; font.pixelSize: 12 }
            Label { text: "Выбрано: " + backend.selectedCount; color: "#93C5FD"; font.pixelSize: 12 }
            Item { Layout.fillWidth: true }
            Label { text: backend.statusText; color: "#94A3B8"; font.pixelSize: 12; elide: Text.ElideRight }
            Label { text: "Qt 6 / QML"; color: "#60A5FA"; font.pixelSize: 11; font.bold: true }
        }
    }

    Dialog {
        id: messageDialog
        title: "Сообщение ученикам"
        background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
        modal: true
        anchors.centerIn: parent
        width: 520

        ColumnLayout {
            anchors.fill: parent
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
        background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
        modal: true
        anchors.centerIn: parent
        width: 480
        property string text: ""
        ColumnLayout {
            anchors.fill: parent
            Label {
                text: errorDialog.text
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        standardButtons: Dialog.Ok
    }

    Menu {
        id: powerMenu
        y: powerButton.height
        MenuItem { text: "Заблокировать Windows"; onTriggered: backend.powerAction("lock_session") }
        MenuItem { text: "Выход из сеанса"; onTriggered: backend.powerAction("logout") }
        MenuItem { text: "Перезагрузить"; onTriggered: backend.powerAction("reboot") }
        MenuItem { text: "Выключить"; onTriggered: backend.powerAction("shutdown") }
    }

    Connections {
        target: backend
        function onError(message) {
            errorDialog.text = message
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
