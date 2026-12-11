import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

Dialog {
    id: discoveryDialog
    title: "Поиск компьютеров в LAN"
    background: Rectangle { color: "#111827"; radius: 12; border.color: "#334155"; border.width: 1 }
    modal: true
    anchors.centerIn: parent
    width: 680
    height: 560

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
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: backend.discoveryRunning
                      ? "Сканирование сети..."
                      : "Найдено: " + backend.discoveryResults.length
                color: "#94A3B8"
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

        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: backend.discoveryResults
            spacing: 3

            delegate: Rectangle {
                width: ListView.view.width
                height: 54
                radius: 7
                color: discoveryDialog.checkedHosts.indexOf(modelData.host) >= 0
                       ? "#1E3A8A" : "#11192B"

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
                            color: "#F8FAFC"
                            font.pixelSize: 13
                        }
                        Label {
                            text: modelData.username + "  " + modelData.os + "  [" + modelData.via + "]"
                            color: "#94A3B8"
                            font.pixelSize: 11
                        }
                    }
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
