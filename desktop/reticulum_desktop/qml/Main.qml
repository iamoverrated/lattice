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
    color: theme.bg
    palette.window: theme.bg
    palette.windowText: theme.text
    palette.base: theme.surfaceAlt
    palette.text: theme.text
    palette.button: theme.surfaceAlt
    palette.buttonText: theme.text
    palette.highlight: theme.accent
    palette.highlightedText: "#ffffff"

    Theme { id: theme }

    SettingsDialog {
        id: settingsDialog
        theme: theme
    }

    property int currentView: 0

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        // Top Window Panel
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: topCol.implicitHeight
            color: theme.surface
            border.color: theme.border
            border.width: 1

            ColumnLayout {
                id: topCol
                anchors.fill: parent
                spacing: 0

                // Classic Titlebar
                Rectangle {
                    Layout.fillWidth: true
                    height: 28
                    color: theme.titleBg

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 8
                        spacing: 8

                        Text {
                            text: "■ RETICULUM NETWORK SYSTEM // DESKTOP CLIENT"
                            color: theme.titleText
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }

                        Item { Layout.fillWidth: true }

                        Button {
                            text: "SETTINGS"
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: settingsDialog.open()
                            background: Rectangle {
                                color: "transparent"
                                border.color: theme.titleText
                                border.width: 1
                            }
                            contentItem: Text {
                                text: parent.text
                                color: theme.titleText
                                font: parent.font
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 6
                                rightPadding: 6
                            }
                        }

                        Button {
                            text: "THEME: " + theme.name.toUpperCase()
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: theme.nextTheme()
                            background: Rectangle {
                                color: "transparent"
                                border.color: theme.titleText
                                border.width: 1
                            }
                            contentItem: Text {
                                text: parent.text
                                color: theme.titleText
                                font: parent.font
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 6
                                rightPadding: 6
                            }
                        }
                    }
                }

                // Navigation & Server Bar
                RowLayout {
                    Layout.fillWidth: true
                    Layout.margins: 10
                    spacing: 10

                    Row {
                        spacing: 2
                        Repeater {
                            model: ["DIRECTORY", "BROWSER", "FILES", "CHAT"]
                            delegate: Button {
                                text: (root.currentView === index ? "■ " : "") + modelData
                                font.family: theme.monoFont
                                font.pixelSize: 11
                                font.bold: true
                                onClicked: root.currentView = index
                                background: Rectangle {
                                    color: root.currentView === index ? theme.border : theme.surfaceAlt
                                    border.color: theme.border
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: root.currentView === index ? theme.surface : theme.text
                                    font: parent.font
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                    leftPadding: 10
                                    rightPadding: 10
                                }
                            }
                        }
                    }

                    TextField {
                        id: serverField
                        Layout.preferredWidth: 230
                        text: backend.serverUrl
                        placeholderText: "http://localhost:8000"
                        font.family: theme.monoFont
                        font.pixelSize: 11
                        color: theme.text
                        background: Rectangle {
                            color: theme.surfaceAlt
                            border.color: theme.border
                            border.width: 1
                        }
                        onAccepted: {
                            backend.serverUrl = text
                            backend.connectAll()
                        }
                    }

                    Button {
                        text: "CONNECT"
                        font.family: theme.monoFont
                        font.pixelSize: 11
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
                        border.color: backend.rnsConnected ? theme.ok : theme.warn
                        Text {
                            id: rnsLbl
                            anchors.centerIn: parent
                            text: backend.rnsConnected ? "RNS: ONLINE" : "RNS: OFFLINE"
                            color: backend.rnsConnected ? theme.ok : theme.warn
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }

                    Rectangle {
                        height: 24
                        implicitWidth: wsLbl.implicitWidth + 16
                        color: "transparent"
                        border.color: backend.wsConnected ? theme.ok : theme.warn
                        Text {
                            id: wsLbl
                            anchors.centerIn: parent
                            text: backend.wsConnected ? "STREAM: LIVE" : "STREAM: OFF"
                            color: backend.wsConnected ? theme.ok : theme.warn
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }

                    Rectangle {
                        height: 24
                        implicitWidth: cntLbl.implicitWidth + 16
                        color: "transparent"
                        border.color: theme.accent
                        Text {
                            id: cntLbl
                            anchors.centerIn: parent
                            text: backend.nodeCount + " NODES"
                            color: theme.accent
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }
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
                theme: theme
                onBrowseNode: function(address) {
                    root.currentView = 1
                    browserView.openAddress(address, false, null)
                }
            }

            BrowserView {
                id: browserView
                theme: theme
                onQueueFile: function(address) {
                    backend.enqueueDownload(address)
                    root.currentView = 2
                }
            }

            FilesView {
                id: filesView
                theme: theme
            }

            ChatView {
                id: chatView
                theme: theme
            }
        }
    }
}
