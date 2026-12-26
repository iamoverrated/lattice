import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Rectangle {
    id: filesRoot
    required property var theme

    color: theme.surface
    border.color: theme.border
    border.width: 1

    property int saveTargetId: -1

    FileDialog {
        id: saveDialog
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (filesRoot.saveTargetId !== -1) {
                backend.saveDownloadToFile(filesRoot.saveTargetId, selectedFile)
                filesRoot.saveTargetId = -1
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            height: 26
            color: theme.titleBg
            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 10
                text: "□ FILE TRANSFER & MEDIA MANAGER // RNS RESOURCE API"
                color: theme.titleText
                font.family: theme.monoFont
                font.pixelSize: 11
                font.bold: true
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 10
            spacing: 8

            TextField {
                id: dlInput
                Layout.fillWidth: true
                placeholderText: "Enter file address (e.g. <hash>:/file/archive.zip)"
                font.family: theme.monoFont
                font.pixelSize: 12
                color: theme.text
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1
                }
                onAccepted: {
                    if (text.trim()) {
                        backend.enqueueDownload(text.trim())
                        text = ""
                    }
                }
            }

            Button {
                text: "Download"
                font.family: theme.monoFont
                font.pixelSize: 11
                onClicked: {
                    if (dlInput.text.trim()) {
                        backend.enqueueDownload(dlInput.text.trim())
                        dlInput.text = ""
                    }
                }
            }
        }

        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.bottomMargin: 10
            clip: true
            model: backend.downloads
            spacing: 6

            delegate: Rectangle {
                width: ListView.view.width
                height: 52
                color: theme.surfaceAlt
                border.color: theme.borderMuted
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    spacing: 12

                    Text {
                        Layout.preferredWidth: 240
                        text: modelData.filename || ""
                        elide: Text.ElideRight
                        color: theme.text
                        font.bold: true
                        font.pixelSize: 13
                    }

                    Text {
                        Layout.preferredWidth: 100
                        text: (modelData.status || "queued").toUpperCase()
                        color: modelData.status === "completed" ? theme.ok : (modelData.status === "failed" ? theme.err : theme.accent)
                        font.family: theme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }

                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: 1
                        value: modelData.progress || 0
                    }

                    Text {
                        text: Math.round((modelData.progress || 0) * 100) + "%"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                    }

                    Button {
                        visible: modelData.status === "completed"
                        text: "SAVE AS..."
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        onClicked: {
                            filesRoot.saveTargetId = modelData.id
                            saveDialog.currentFile = modelData.filename
                            saveDialog.open()
                        }
                    }

                    Button {
                        visible: modelData.status === "queued" || modelData.status === "downloading"
                        text: "CANCEL"
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        onClicked: backend.cancelDownload(modelData.id)
                    }

                    Button {
                        text: "Delete"
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        onClicked: backend.deleteDownload(modelData.id)
                    }
                }
            }
        }
    }
}
