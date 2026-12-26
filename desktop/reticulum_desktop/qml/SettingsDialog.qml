import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: settingsDialog
    required property var theme

    title: "SETTINGS // LATTICE"
    modal: true
    anchors.centerIn: parent
    width: 620
    height: 520

    property string configPath: ""
    property string noticeText: ""

    onOpened: {
        noticeText = ""
        serverUrlInput.text = backend.serverUrl
        backend.fetchSettings()
    }

    Connections {
        target: backend
        function onSettingsLoaded(data) {
            nameInput.text = data.lxmf_display_name || "Lattice"
            settingsDialog.configPath = data.rns_config_path || ""
            rnsConfigInput.text = data.rns_config_text || ""
        }
        function onSettingsSaved(restartRequired) {
            settingsDialog.noticeText = restartRequired
                ? "Saved! Restart Lattice for Reticulum interface changes to take effect."
                : "Settings saved."
        }
    }

    background: Rectangle {
        color: theme.surface
        border.color: theme.border
        border.width: 1
    }

    header: Rectangle {
        height: 30
        color: theme.titleBg
        Text {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.leftMargin: 10
            text: "■ SETTINGS // LATTICE"
            color: theme.titleText
            font.family: theme.monoFont
            font.pixelSize: 11
            font.bold: true
        }
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: "Backend URL:"
                Layout.preferredWidth: 130
                color: theme.text
                font.family: theme.monoFont
                font.pixelSize: 11
            }
            TextField {
                id: serverUrlInput
                Layout.fillWidth: true
                font.family: theme.monoFont
                font.pixelSize: 11
                color: theme.text
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: "LXMF Name:"
                Layout.preferredWidth: 130
                color: theme.text
                font.family: theme.monoFont
                font.pixelSize: 11
            }
            TextField {
                id: nameInput
                Layout.fillWidth: true
                placeholderText: "Lattice"
                font.family: theme.monoFont
                font.pixelSize: 11
                color: theme.text
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: "Theme:"
                Layout.preferredWidth: 130
                color: theme.text
                font.family: theme.monoFont
                font.pixelSize: 11
            }
            Button {
                text: theme.name.toUpperCase() + " (Click to cycle)"
                font.family: theme.monoFont
                font.pixelSize: 11
                onClicked: theme.nextTheme()
            }
            Item { Layout.fillWidth: true }
        }

        Text {
            text: "Reticulum Config (" + (settingsDialog.configPath || "default") + "):"
            color: theme.textMuted
            font.family: theme.monoFont
            font.pixelSize: 10
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            TextArea {
                id: rnsConfigInput
                font.family: theme.monoFont
                font.pixelSize: 11
                color: theme.text
                wrapMode: TextEdit.NoWrap
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1
                }
            }
        }

        Text {
            visible: settingsDialog.noticeText !== ""
            text: settingsDialog.noticeText
            color: theme.ok
            font.family: theme.monoFont
            font.pixelSize: 11
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            Button {
                text: "Close"
                font.family: theme.monoFont
                font.pixelSize: 11
                onClicked: settingsDialog.close()
            }
            Button {
                text: "Save"
                font.family: theme.monoFont
                font.pixelSize: 11
                onClicked: {
                    if (serverUrlInput.text.trim() && serverUrlInput.text.trim() !== backend.serverUrl) {
                        backend.serverUrl = serverUrlInput.text.trim()
                        backend.connectAll()
                    }
                    backend.saveSettings(nameInput.text, rnsConfigInput.text)
                }
            }
        }
    }
}
