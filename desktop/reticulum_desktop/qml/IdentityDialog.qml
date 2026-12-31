import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Dialog {
    id: idDialog
    required property var theme

    title: "IDENTITY // BACKUP & SHARE"
    modal: true
    anchors.centerIn: parent
    width: 560
    height: 540

    property string noticeText: ""

    onOpened: {
        noticeText = ""
        backend.fetchIdentityShare()
    }

    Connections {
        target: backend
        function onIdentityExported(path) {
            idDialog.noticeText = "Encrypted backup saved to " + path
        }
        function onIdentityImported(msg) {
            idDialog.noticeText = msg
        }
    }

    FileDialog {
        id: exportFileDialog
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        onAccepted: backend.exportIdentityBackup(passphraseInput.text, selectedFile)
    }

    FileDialog {
        id: importFileDialog
        fileMode: FileDialog.OpenFile
        onAccepted: backend.importIdentityBackup(selectedFile, passphraseInput.text)
    }

    background: Item {
        Rectangle {
            anchors.fill: idFrame
            anchors.leftMargin: 3
            anchors.topMargin: 3
            anchors.rightMargin: -3
            anchors.bottomMargin: -3
            color: idDialog.theme.border
            opacity: 0.85
        }
        Rectangle {
            id: idFrame
            anchors.fill: parent
            color: idDialog.theme.surface
            border.color: idDialog.theme.border
            border.width: 1
        }
    }

    header: RetroTitleBar {
        theme: idDialog.theme
        title: "■ LXMF IDENTITY // QR SHARE & ENCRYPTED BACKUP"
        barHeight: 30
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            // QR Code box
            Rectangle {
                width: 164
                height: 164
                color: "#ffffff"
                border.color: idDialog.theme.border
                border.width: 1

                Grid {
                    id: qrGrid
                    anchors.centerIn: parent
                    readonly property var matrix: (backend.identityShare && backend.identityShare.qr_matrix) || []
                    readonly property int sz: matrix.length || 1
                    readonly property int modPx: Math.max(2, Math.floor(144 / sz))
                    columns: sz
                    rows: sz
                    spacing: 0

                    Repeater {
                        model: qrGrid.sz * qrGrid.sz
                        delegate: Rectangle {
                            width: qrGrid.modPx
                            height: qrGrid.modPx
                            color: {
                                var r = Math.floor(index / qrGrid.sz)
                                var c = index % qrGrid.sz
                                var row = qrGrid.matrix[r]
                                return (row && row[c] === 1) ? "#111111" : "#ffffff"
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    text: "SHAREABLE LXMF URI"
                    color: idDialog.theme.textMuted
                    font.family: idDialog.theme.monoFont
                    font.pixelSize: 10
                    font.bold: true
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: uriTxt.implicitHeight + 12
                    color: idDialog.theme.surfaceAlt
                    border.color: idDialog.theme.borderMuted
                    border.width: 1
                    Text {
                        id: uriTxt
                        anchors.fill: parent
                        anchors.margins: 6
                        wrapMode: Text.WrapAnywhere
                        text: (backend.identityShare && backend.identityShare.uri) || "(initializing...)"
                        color: idDialog.theme.text
                        font.family: idDialog.theme.monoFont
                        font.pixelSize: 11
                    }
                }

                RowLayout {
                    spacing: 6
                    RetroButton {
                        theme: idDialog.theme
                        variant: "primary"
                        compact: true
                        text: "COPY URI"
                        onClicked: {
                            var u = (backend.identityShare && backend.identityShare.uri) || ""
                            if (u) backend.copyToClipboard(u)
                        }
                    }
                    RetroButton {
                        theme: idDialog.theme
                        compact: true
                        text: "COPY HASH"
                        onClicked: backend.copyToClipboard(backend.lxmfAddress)
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: idDialog.theme.borderMuted }

        Text {
            text: "■ ENCRYPTED IDENTITY BACKUP / RESTORE"
            color: idDialog.theme.textMuted
            font.family: idDialog.theme.monoFont
            font.pixelSize: 10
            font.bold: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: "Passphrase:"
                color: idDialog.theme.text
                font.family: idDialog.theme.monoFont
                font.pixelSize: 11
            }
            RetroTextField {
                id: passphraseInput
                theme: idDialog.theme
                Layout.fillWidth: true
                echoMode: TextInput.Password
                placeholderText: "Enter backup passphrase..."
                font.pixelSize: 11
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            RetroButton {
                theme: idDialog.theme
                enabled: passphraseInput.text.length > 0
                text: "EXPORT BACKUP..."
                onClicked: exportFileDialog.open()
            }
            RetroButton {
                theme: idDialog.theme
                enabled: passphraseInput.text.length > 0
                text: "IMPORT BACKUP..."
                onClicked: importFileDialog.open()
            }
            Item { Layout.fillWidth: true }
        }

        Text {
            visible: idDialog.noticeText !== ""
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: idDialog.noticeText
            color: idDialog.theme.ok
            font.family: idDialog.theme.monoFont
            font.pixelSize: 11
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            RetroButton {
                theme: idDialog.theme
                text: "CLOSE"
                onClicked: idDialog.close()
            }
        }
    }
}
