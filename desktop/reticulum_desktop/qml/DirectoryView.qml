import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RetroWindow {
    id: dirRoot
    signal browseNode(string address)

    title: "□ NODE DIRECTORY // NOMADNET.NODE"

    RowLayout {
        Layout.fillWidth: true
        Layout.margins: 10
        spacing: 8

        RetroTextField {
            theme: dirRoot.theme
            Layout.fillWidth: true
            placeholderText: "Filter by node name or destination hash..."
            onTextChanged: backend.directoryNodesModel.filterText = text
        }

        RetroButton {
            theme: dirRoot.theme
            text: "REFRESH"
            onClicked: backend.fetchNodes("")
        }
    }

    ListView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 10
        Layout.rightMargin: 10
        Layout.bottomMargin: 10
        clip: true
        model: backend.directoryNodesModel
        spacing: 4

        delegate: Rectangle {
            width: ListView.view.width
            height: 44
            color: dirRoot.theme.surfaceAlt
            border.color: dirRoot.theme.borderMuted
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 10

                Text {
                    Layout.preferredWidth: 260
                    text: displayName || "(unnamed node)"
                    elide: Text.ElideRight
                    color: displayName ? dirRoot.theme.text : dirRoot.theme.textMuted
                    font.bold: true
                    font.pixelSize: 13
                }

                Text {
                    Layout.fillWidth: true
                    text: destinationHash || ""
                    elide: Text.ElideMiddle
                    color: dirRoot.theme.textMuted
                    font.family: dirRoot.theme.monoFont
                    font.pixelSize: 11
                }

                Text {
                    text: hops + "H"
                    color: dirRoot.theme.textMuted
                    font.family: dirRoot.theme.monoFont
                    font.pixelSize: 11
                }

                Text {
                    text: announceCount + " ANN"
                    color: dirRoot.theme.textMuted
                    font.family: dirRoot.theme.monoFont
                    font.pixelSize: 11
                }

                RetroButton {
                    theme: dirRoot.theme
                    compact: true
                    text: "COPY"
                    onClicked: backend.copyToClipboard(destinationHash)
                }

                RetroButton {
                    theme: dirRoot.theme
                    variant: "primary"
                    compact: true
                    text: "BROWSE"
                    onClicked: dirRoot.browseNode(destinationHash + ":/page/index.mu")
                }
            }
        }
    }
}
