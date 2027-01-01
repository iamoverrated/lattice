import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: settingsDialog
    required property var theme
    signal openNetworkTab()

    title: "SETTINGS // LATTICE"
    modal: true
    anchors.centerIn: parent
    width: 660
    height: 580

    property string configPath: ""
    property string noticeText: ""
    property bool advancedMode: false
    property string profileMode: "embedded"

    onOpened: {
        noticeText = ""
        advancedMode = false
        profileMode = backend.backendMode || "embedded"
        serverUrlInput.text = backend.remoteServerUrl || backend.serverUrl
        trayCheck.checked = backend.minimizeToTray
        notifyCheck.checked = backend.notificationsEnabled
        backend.fetchSettings()
    }

    Connections {
        target: backend
        function onSettingsLoaded(data) {
            nameInput.text = data.lxmf_display_name || "Lattice"
            settingsDialog.configPath = data.rns_config_path || ""
            rnsConfigInput.text = data.rns_config_text || ""
            var ret = data.reticulum || ({})
            transportCheck.checked = !!ret.enable_transport
            shareCheck.checked = ret.share_instance !== undefined ? !!ret.share_instance : true
            sharedPortInput.text = String(ret.shared_instance_port || 37428)
            logLevelInput.text = String(ret.loglevel !== undefined ? ret.loglevel : 4)
        }
        function onSettingsSaved(restartRequired) {
            settingsDialog.noticeText = restartRequired
                ? "Saved! Restart Lattice for Reticulum changes to take effect."
                : "Settings saved."
        }
    }

    background: Item {
        Rectangle {
            anchors.fill: dialogFrame
            anchors.leftMargin: 3
            anchors.topMargin: 3
            anchors.rightMargin: -3
            anchors.bottomMargin: -3
            color: settingsDialog.theme.border
            opacity: 0.85
        }
        Rectangle {
            id: dialogFrame
            anchors.fill: parent
            color: settingsDialog.theme.surface
            border.color: settingsDialog.theme.border
            border.width: 1
        }
    }

    header: RetroTitleBar {
        theme: settingsDialog.theme
        title: "■ SETTINGS // LATTICE"
        barHeight: 30
    }

    contentItem: ColumnLayout {
        spacing: 10

        // Mode Switcher
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            RetroButton {
                theme: settingsDialog.theme
                variant: "tab"
                compact: true
                active: !settingsDialog.advancedMode
                text: "GENERAL"
                onClicked: settingsDialog.advancedMode = false
            }
            RetroButton {
                theme: settingsDialog.theme
                variant: "tab"
                compact: true
                active: settingsDialog.advancedMode
                text: "ADVANCED (RAW INI)"
                onClicked: settingsDialog.advancedMode = true
            }
            Item { Layout.fillWidth: true }
            RetroButton {
                theme: settingsDialog.theme
                compact: true
                text: "MANAGE INTERFACES →"
                onClicked: {
                    settingsDialog.close()
                    settingsDialog.openNetworkTab()
                }
            }
        }

        // GENERAL TAB
        ColumnLayout {
            visible: !settingsDialog.advancedMode
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10

            // Appearance
            Text {
                text: "■ APPEARANCE"
                color: settingsDialog.theme.textMuted
                font.family: settingsDialog.theme.monoFont
                font.pixelSize: 10
                font.bold: true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Text {
                    text: "Theme:"
                    Layout.preferredWidth: 110
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                Repeater {
                    model: ["yorha", "bunker", "platinum", "graphite"]
                    delegate: RetroButton {
                        theme: settingsDialog.theme
                        variant: "tab"
                        compact: true
                        active: backend.themeName === modelData
                        text: modelData.toUpperCase()
                        onClicked: backend.themeName = modelData
                    }
                }
                Item { Layout.fillWidth: true }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.theme.borderMuted }

            // Client & LXMF
            Text {
                text: "■ CLIENT & LXMF"
                color: settingsDialog.theme.textMuted
                font.family: settingsDialog.theme.monoFont
                font.pixelSize: 10
                font.bold: true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    text: "Backend:"
                    Layout.preferredWidth: 110
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                RetroButton {
                    theme: settingsDialog.theme
                    compact: true
                    variant: settingsDialog.profileMode === "embedded" ? "primary" : "default"
                    text: "EMBEDDED LOCAL"
                    onClicked: settingsDialog.profileMode = "embedded"
                }
                RetroButton {
                    theme: settingsDialog.theme
                    compact: true
                    variant: settingsDialog.profileMode === "remote" ? "primary" : "default"
                    text: "REMOTE PI / SERVER"
                    onClicked: settingsDialog.profileMode = "remote"
                }
                Item { Layout.fillWidth: true }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    text: settingsDialog.profileMode === "remote" ? "Remote URL:" : "Active URL:"
                    Layout.preferredWidth: 110
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                RetroTextField {
                    id: serverUrlInput
                    theme: settingsDialog.theme
                    Layout.fillWidth: true
                    enabled: settingsDialog.profileMode === "remote"
                    placeholderText: "http://raspberrypi.local:8000"
                    text: settingsDialog.profileMode === "remote" ? (backend.remoteServerUrl || "") : backend.serverUrl
                    font.pixelSize: 11
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    text: "LXMF Name:"
                    Layout.preferredWidth: 110
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                RetroTextField {
                    id: nameInput
                    theme: settingsDialog.theme
                    Layout.fillWidth: true
                    placeholderText: "Lattice"
                    font.pixelSize: 11
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 16
                RetroCheckBox {
                    id: trayCheck
                    theme: settingsDialog.theme
                    text: "Minimize to tray on close"
                }
                RetroCheckBox {
                    id: notifyCheck
                    theme: settingsDialog.theme
                    text: "Desktop notifications for LXMF"
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.theme.borderMuted }

            // Reticulum [reticulum] core settings
            Text {
                text: "■ RETICULUM CORE ([reticulum])"
                color: settingsDialog.theme.textMuted
                font.family: settingsDialog.theme.monoFont
                font.pixelSize: 10
                font.bold: true
            }

            RetroCheckBox {
                id: transportCheck
                theme: settingsDialog.theme
                text: "Enable Transport (route traffic for other peers; recommended on always-on nodes)"
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                RetroCheckBox {
                    id: shareCheck
                    theme: settingsDialog.theme
                    text: "Share Instance (rnsd)"
                }
                Text {
                    text: "Port:"
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                RetroTextField {
                    id: sharedPortInput
                    theme: settingsDialog.theme
                    Layout.preferredWidth: 80
                    font.pixelSize: 11
                }
                Text {
                    text: "Log Level (0-7):"
                    color: settingsDialog.theme.text
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                }
                RetroTextField {
                    id: logLevelInput
                    theme: settingsDialog.theme
                    Layout.preferredWidth: 50
                    font.pixelSize: 11
                }
                Item { Layout.fillWidth: true }
            }

            Item { Layout.fillHeight: true }
        }

        // ADVANCED (RAW INI) TAB
        ColumnLayout {
            visible: settingsDialog.advancedMode
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 6

            Text {
                text: "Reticulum Config (" + (settingsDialog.configPath || "default") + "):"
                color: settingsDialog.theme.textMuted
                font.family: settingsDialog.theme.monoFont
                font.pixelSize: 10
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: rnsConfigInput
                    font.family: settingsDialog.theme.monoFont
                    font.pixelSize: 11
                    color: settingsDialog.theme.text
                    selectionColor: settingsDialog.theme.accent
                    selectedTextColor: "#ffffff"
                    wrapMode: TextEdit.NoWrap
                    background: Rectangle {
                        radius: 0
                        color: settingsDialog.theme.surfaceAlt
                        border.color: settingsDialog.theme.border
                        border.width: 1
                    }
                }
            }
        }

        Text {
            visible: settingsDialog.noticeText !== ""
            text: settingsDialog.noticeText
            color: settingsDialog.theme.ok
            font.family: settingsDialog.theme.monoFont
            font.pixelSize: 11
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            RetroButton {
                theme: settingsDialog.theme
                text: "CLOSE"
                onClicked: settingsDialog.close()
            }
            RetroButton {
                theme: settingsDialog.theme
                variant: "primary"
                text: "SAVE"
                onClicked: {
                    backend.applyBackendProfile(settingsDialog.profileMode, serverUrlInput.text)
                    backend.minimizeToTray = trayCheck.checked
                    backend.notificationsEnabled = notifyCheck.checked
                    if (settingsDialog.advancedMode) {
                        backend.saveSettings(nameInput.text, rnsConfigInput.text)
                    } else {
                        var portNum = parseInt(sharedPortInput.text, 10) || 37428
                        var lvlNum = parseInt(logLevelInput.text, 10)
                        if (isNaN(lvlNum)) lvlNum = 4
                        backend.saveStructuredSettings(
                            nameInput.text,
                            transportCheck.checked,
                            shareCheck.checked,
                            portNum,
                            lvlNum
                        )
                    }
                }
            }
        }
    }
}
