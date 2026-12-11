import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Theme.js" as Theme
import "."

Dialog {
    id: discoveryDialog
    title: "Поиск компьютеров в LAN"
    background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: Math.min(680, Overlay.overlay ? Overlay.overlay.width - 32 : 680)
    height: Math.min(560, Overlay.overlay ? Overlay.overlay.height - 32 : 560)

    property var checkedHosts: []

    function toggleHost(host) {
        var copy = checkedHosts.slice()
        var index = copy.indexOf(host)
        if (index >= 0)
            copy.splice(index, 1)
        else
            copy.push(host)
        checkedHosts = copy
    }

    function selectedDevices() {
        var result = []
        for (var i = 0; i < backend.discoveryResults.length; ++i) {
            var item = backend.discoveryResults[i]
            if (checkedHosts.indexOf(item.host) >= 0)
                result.push(item)
        }
        return result
    }

    onOpened: {
        checkedHosts = []
        backend.startDiscovery()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: backend.discoveryRunning
                      ? "Сканирование сети..."
                      : "Найдено: " + backend.discoveryResults.length
                color: Theme.muted
            }
            BusyIndicator {
                running: backend.discoveryRunning
                visible: running
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
            }
            Button {
                text: "Сканировать"
                enabled: !backend.discoveryRunning
                onClicked: backend.startDiscovery()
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
                id: resultList
                anchors.fill: parent
                anchors.margins: 2
                clip: true
                model: backend.discoveryResults
                spacing: 3

                delegate: Rectangle {
                    width: resultList.width
                    height: 54
                    radius: 7
                    color: discoveryDialog.checkedHosts.indexOf(modelData.host) >= 0
                           ? "#1E3A8A" : Theme.face

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 8

                        CheckBox {
                            checked: discoveryDialog.checkedHosts.indexOf(modelData.host) >= 0
                            onToggled: discoveryDialog.toggleHost(modelData.host)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Label {
                                text: modelData.hostname + " — " + modelData.host + ":" + modelData.port
                                color: Theme.text
                                font.pixelSize: 13
                            }
                            Label {
                                text: modelData.username + "  " + modelData.os + "  [" + modelData.via + "]"
                                color: Theme.muted
                                font.pixelSize: 11
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent
                width: parent.width - 60
                spacing: 8
                visible: backend.discoveryResults.length === 0 && !backend.discoveryRunning
                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    width: 48
                    height: 48
                    radius: 24
                    color: Theme.accentSoft
                    border.width: 1
                    border.color: Theme.border
                    Label {
                        anchors.centerIn: parent
                        text: "LAN"
                        color: Theme.title
                        font.bold: true
                        font.pixelSize: 12
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: "Пока никого не нашли"
                    color: Theme.text
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                }
                Label {
                    Layout.fillWidth: true
                    text: "Нажмите «Сканировать» или проверьте брандмауэр и общую сеть."
                    color: Theme.muted
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    horizontalAlignment: Text.AlignHCenter
                }
            }

            ColumnLayout {
                anchors.centerIn: parent
                width: parent.width - 60
                spacing: 10
                visible: backend.discoveryResults.length === 0 && backend.discoveryRunning
                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter
                    running: true
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32
                }
                Label {
                    Layout.fillWidth: true
                    text: "Сканируем локальную сеть…"
                    color: Theme.muted
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }
    }

    standardButtons: Dialog.Ok | Dialog.Cancel
    onAccepted: {
        backend.addDiscovered(selectedDevices())
        checkedHosts = []
    }
}
