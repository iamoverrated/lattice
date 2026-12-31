import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

RetroWindow {
    id: filesRoot
    title: "□ FILE TRANSFER & MEDIA MANAGER // RNS RESOURCE API"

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

    RowLayout {
        Layout.fillWidth: true
        Layout.margins: 10
        spacing: 8

        RetroTextField {
            id: dlInput
            theme: filesRoot.theme
            Layout.fillWidth: true
            placeholderText: "Enter file address (e.g. <hash>:/file/archive.zip)"
            onAccepted: {
                if (text.trim()) {
                    backend.enqueueDownload(text.trim())
                    text = ""
                }
            }
        }

        RetroButton {
            theme: filesRoot.theme
            variant: "primary"
            text: "DOWNLOAD"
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
            color: filesRoot.theme.surfaceAlt
            border.color: filesRoot.theme.borderMuted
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
                    color: filesRoot.theme.text
                    font.bold: true
                    font.pixelSize: 13
                }

                Text {
                    Layout.preferredWidth: 100
                    text: (modelData.status || "queued").toUpperCase()
                    color: modelData.status === "completed" ? filesRoot.theme.ok : (modelData.status === "failed" ? filesRoot.theme.err : filesRoot.theme.accent)
                    font.family: filesRoot.theme.monoFont
                    font.pixelSize: 11
                    font.bold: true
                }

                RetroProgressBar {
                    theme: filesRoot.theme
                    Layout.fillWidth: true
                    from: 0
                    to: 1
                    value: modelData.progress || 0
                }

                Text {
                    text: Math.round((modelData.progress || 0) * 100) + "%"
                    color: filesRoot.theme.textMuted
                    font.family: filesRoot.theme.monoFont
                    font.pixelSize: 11
                }

                RetroButton {
                    theme: filesRoot.theme
                    variant: "primary"
                    compact: true
                    visible: modelData.status === "completed"
                    text: "SAVE AS..."
                    onClicked: {
                        filesRoot.saveTargetId = modelData.id
                        saveDialog.currentFile = modelData.filename
                        saveDialog.open()
                    }
                }

                RetroButton {
                    theme: filesRoot.theme
                    compact: true
                    visible: modelData.status === "queued" || modelData.status === "downloading"
                    text: "CANCEL"
                    onClicked: backend.cancelDownload(modelData.id)
                }

                RetroButton {
                    theme: filesRoot.theme
                    variant: "danger"
                    compact: true
                    text: "DELETE"
                    onClicked: backend.deleteDownload(modelData.id)
                }
            }
        }
    }
}
