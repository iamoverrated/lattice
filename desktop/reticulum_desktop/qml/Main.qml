import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 1240
    height: 820
    minimumWidth: 880
    minimumHeight: 600
    visible: true
    title: "RNS // RETICULUM DESKTOP"
    color: appTheme.bg
    palette.window: appTheme.bg
    palette.windowText: appTheme.text
    palette.base: appTheme.surfaceAlt
    palette.text: appTheme.text
    palette.button: appTheme.surfaceAlt
    palette.buttonText: appTheme.text
    palette.highlight: appTheme.accent
    palette.highlightedText: "#ffffff"

    Theme { id: appTheme }

    // 24x24 subtle grid background matching site/styles.css
    Canvas {
        id: gridCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.strokeStyle = appTheme.border
            ctx.globalAlpha = 0.06
            ctx.lineWidth = 1
            var step = 24
            ctx.beginPath()
            for (var x = 0; x < width; x += step) {
                ctx.moveTo(x + 0.5, 0)
                ctx.lineTo(x + 0.5, height)
            }
            for (var y = 0; y < height; y += step) {
                ctx.moveTo(0, y + 0.5)
                ctx.lineTo(width, y + 0.5)
            }
            ctx.stroke()
        }
        Connections {
            target: appTheme
            function onNameChanged() { gridCanvas.requestPaint() }
        }
    }

    Connections {
        target: backend
        function onOpenChatRequested() {
            root.currentView = 3
        }
    }

    SettingsDialog {
        id: settingsDialog
        theme: appTheme
        onOpenNetworkTab: root.currentView = 4
    }

    AboutDialog {
        id: aboutDialog
        theme: appTheme
    }

    property int currentView: 0

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        // Top Window Panel
        RetroWindow {
            Layout.fillWidth: true
            theme: appTheme
            title: "■ RETICULUM NETWORK SYSTEM // LATTICE"
            titleBarHeight: 28

            headerActions: [
                RetroButton {
                    theme: appTheme
                    variant: "titlebar"
                    text: "ABOUT"
                    onClicked: aboutDialog.open()
                },
                RetroButton {
                    theme: appTheme
                    variant: "titlebar"
                    text: "SETTINGS"
                    onClicked: settingsDialog.open()
                },
                RetroButton {
                    theme: appTheme
                    variant: "titlebar"
                    text: "THEME: " + appTheme.name.toUpperCase()
                    onClicked: appTheme.nextTheme()
                }
            ]

            // Navigation & Server Bar
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: 10
                spacing: 10

                Row {
                    spacing: 4
                    Repeater {
                        model: ["DIRECTORY", "BROWSER", "FILES", "CHAT", "NETWORK"]
                        delegate: RetroButton {
                            theme: appTheme
                            variant: "tab"
                            active: root.currentView === index
                            text: {
                                var prefix = root.currentView === index ? "■ " : ""
                                if (index === 3 && backend.unreadCount > 0) {
                                    return prefix + modelData + " (" + backend.unreadCount + ")"
                                }
                                return prefix + modelData
                            }
                            onClicked: {
                                root.currentView = index
                                if (index === 3) backend.clearUnread()
                            }
                        }
                    }
                }

                RetroTextField {
                    id: serverField
                    theme: appTheme
                    Layout.preferredWidth: 230
                    text: backend.serverUrl
                    placeholderText: "http://localhost:8000"
                    font.pixelSize: 11
                    onAccepted: {
                        backend.serverUrl = text
                        backend.connectAll()
                    }
                }

                RetroButton {
                    theme: appTheme
                    variant: "primary"
                    text: "CONNECT"
                    onClicked: {
                        backend.serverUrl = serverField.text
                        backend.connectAll()
                    }
                }

                Item { Layout.fillWidth: true }

                Rectangle {
                    height: 24
                    implicitWidth: rnsLbl.implicitWidth + 16
                    color: "transparent"
                    border.color: backend.rnsConnected ? appTheme.ok : appTheme.warn
                    Text {
                        id: rnsLbl
                        anchors.centerIn: parent
                        text: backend.rnsConnected ? "RNS: ONLINE" : "RNS: OFFLINE"
                        color: backend.rnsConnected ? appTheme.ok : appTheme.warn
                        font.family: appTheme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }
                }

                Rectangle {
                    height: 24
                    implicitWidth: wsLbl.implicitWidth + 16
                    color: "transparent"
                    border.color: backend.wsConnected ? appTheme.ok : appTheme.warn
                    Text {
                        id: wsLbl
                        anchors.centerIn: parent
                        text: backend.wsConnected ? "STREAM: LIVE" : "STREAM: OFF"
                        color: backend.wsConnected ? appTheme.ok : appTheme.warn
                        font.family: appTheme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }
                }

                Rectangle {
                    height: 24
                    implicitWidth: cntLbl.implicitWidth + 16
                    color: "transparent"
                    border.color: appTheme.accent
                    Text {
                        id: cntLbl
                        anchors.centerIn: parent
                        text: backend.nodeCount + " NODES"
                        color: appTheme.accent
                        font.family: appTheme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }
                }
            }
        }

        // Main Views
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: root.currentView

            DirectoryView {
                id: directoryView
                theme: appTheme
                onBrowseNode: function(address) {
                    root.currentView = 1
                    browserView.openAddress(address, false, null)
                }
            }

            BrowserView {
                id: browserView
                theme: appTheme
                onQueueFile: function(address) {
                    backend.enqueueDownload(address)
                    root.currentView = 2
                }
            }

            FilesView {
                id: filesView
                theme: appTheme
            }

            ChatView {
                id: chatView
                theme: appTheme
            }

            NetworkView {
                id: networkView
                theme: appTheme
                onBrowseNode: function(address) {
                    root.currentView = 1
                    browserView.openAddress(address, false, null)
                }
            }
        }
    }
}
