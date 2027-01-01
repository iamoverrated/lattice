import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: aboutDialog
    required property var theme

    title: "ABOUT // LATTICE"
    modal: true
    anchors.centerIn: parent
    width: 520
    height: 430

    background: Item {
        Rectangle {
            anchors.fill: aboutFrame
            anchors.leftMargin: 3
            anchors.topMargin: 3
            anchors.rightMargin: -3
            anchors.bottomMargin: -3
            color: aboutDialog.theme.border
            opacity: 0.85
        }
        Rectangle {
            id: aboutFrame
            anchors.fill: parent
            color: aboutDialog.theme.surface
            border.color: aboutDialog.theme.border
            border.width: 1
        }
    }

    header: RetroTitleBar {
        theme: aboutDialog.theme
        title: "■ ABOUT & HELP // LATTICE"
        barHeight: 30
    }

    contentItem: ColumnLayout {
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: headerInfo.implicitHeight + 20
            color: aboutDialog.theme.surfaceAlt
            border.color: aboutDialog.theme.borderMuted
            border.width: 1

            ColumnLayout {
                id: headerInfo
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4

                Text {
                    text: "LATTICE // v0.2.2"
                    color: aboutDialog.theme.text
                    font.family: aboutDialog.theme.monoFont
                    font.pixelSize: 16
                    font.bold: true
                    font.letterSpacing: 1.2
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: "Standalone Qt 6 / QML desktop client for Reticulum (RNS), NomadNet, and LXMF."
                    color: aboutDialog.theme.textMuted
                    font.pixelSize: 12
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 16
            rowSpacing: 6

            Text { text: "AUTHOR"; color: aboutDialog.theme.textMuted; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11; font.bold: true }
            Text { text: "iamoverrated"; color: aboutDialog.theme.text; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11 }

            Text { text: "LICENSE"; color: aboutDialog.theme.textMuted; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11; font.bold: true }
            Text { text: "MIT License"; color: aboutDialog.theme.text; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11 }

            Text { text: "GITHUB"; color: aboutDialog.theme.textMuted; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11; font.bold: true }
            Text { text: "https://github.com/iamoverrated/lattice"; color: aboutDialog.theme.accent; font.family: aboutDialog.theme.monoFont; font.pixelSize: 11 }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: aboutDialog.theme.surfaceAlt
            border.color: aboutDialog.theme.borderMuted
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4

                Text {
                    text: "■ QUICK GUIDE"
                    color: aboutDialog.theme.text
                    font.family: aboutDialog.theme.monoFont
                    font.pixelSize: 11
                    font.bold: true
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: aboutDialog.theme.textMuted
                    font.pixelSize: 11
                    text: "• DIRECTORY: Browse live NomadNet announces.\n• BROWSER: Open Micron (.mu) pages, forms, and bookmarks.\n• FILES: Queue and save Reticulum Resource transfers.\n• CHAT: Send/receive LXMF messages with friends & propagation nodes.\n• NETWORK: Inspect rnsd mode, traffic, paths, and run the Interface/RNode wizard."
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            RetroButton {
                theme: aboutDialog.theme
                text: "OPEN GITHUB"
                onClicked: backend.openExternalUrl("https://github.com/iamoverrated/lattice")
            }
            RetroButton {
                theme: aboutDialog.theme
                text: "RELEASES"
                onClicked: backend.openExternalUrl("https://github.com/iamoverrated/lattice/releases")
            }
            Item { Layout.fillWidth: true }
            RetroButton {
                theme: aboutDialog.theme
                variant: "primary"
                text: "CLOSE"
                onClicked: aboutDialog.close()
            }
        }
    }
}
