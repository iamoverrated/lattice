import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: dirRoot
    required property var theme
    signal browseNode(string address)

    color: theme.surface
    border.color: theme.border
    border.width: 1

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
                text: "□ NODE DIRECTORY // NOMADNET.NODE"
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
                Layout.fillWidth: true
                placeholderText: "Filter by node name or destination hash..."
                font.family: theme.monoFont
                font.pixelSize: 12
                color: theme.text
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1
                }
                onTextChanged: backend.directoryNodesModel.filterText = text
            }

            Button {
                text: "Refresh"
                font.family: theme.monoFont
                font.pixelSize: 11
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
                color: theme.surfaceAlt
                border.color: theme.borderMuted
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
                        color: displayName ? theme.text : theme.textMuted
                        font.bold: true
                        font.pixelSize: 13
                    }

                    Text {
                        Layout.fillWidth: true
                        text: destinationHash || ""
                        elide: Text.ElideMiddle
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                    }

                    Text {
                        text: hops + "H"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                    }

                    Text {
                        text: announceCount + " ANN"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                    }

                    Button {
                        text: "COPY"
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        onClicked: backend.copyToClipboard(destinationHash)
                    }

                    Button {
                        text: "BROWSE"
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        onClicked: dirRoot.browseNode(destinationHash + ":/page/index.mu")
                    }
                }
            }
        }
    }
}
