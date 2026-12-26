import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: chatRoot
    required property var theme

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
                text: "□ LXMF MESSAGING // COMMUNITY LAYER"
                color: theme.titleText
                font.family: theme.monoFont
                font.pixelSize: 11
                font.bold: true
            }
        }

        // Own LXMF Address + Propagation Node Bar
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 10
            spacing: 8

            Text {
                text: "MY LXMF:"
                color: theme.textMuted
                font.family: theme.monoFont
                font.pixelSize: 11
                font.bold: true
            }

            Text {
                Layout.fillWidth: true
                text: backend.lxmfAddress || "(initializing...)"
                elide: Text.ElideMiddle
                color: theme.text
                font.family: theme.monoFont
                font.pixelSize: 11
            }

            Button {
                text: "Copy"
                font.family: theme.monoFont
                font.pixelSize: 10
                onClicked: backend.copyToClipboard(backend.lxmfAddress)
            }

            Button {
                text: "Announce"
                font.family: theme.monoFont
                font.pixelSize: 10
                onClicked: backend.announceLxmf()
            }

            TextField {
                id: propField
                Layout.preferredWidth: 210
                text: backend.propagationNode
                placeholderText: "Propagation node hash (optional)"
                font.family: theme.monoFont
                font.pixelSize: 10
                color: theme.text
                background: Rectangle {
                    color: theme.surfaceAlt
                    border.color: theme.borderMuted
                    border.width: 1
                }
                onAccepted: backend.setPropagationNode(text)
            }

            Button {
                text: "Set Prop"
                font.family: theme.monoFont
                font.pixelSize: 10
                onClicked: backend.setPropagationNode(propField.text)
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.bottomMargin: 10
            spacing: 10

            // Left: Friends, Conversations, Discovered Peers, Blocked
            Rectangle {
                Layout.preferredWidth: 270
                Layout.fillHeight: true
                color: theme.surfaceAlt
                border.color: theme.border
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        TextField {
                            id: newPeerField
                            Layout.fillWidth: true
                            placeholderText: "Peer LXMF hash..."
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            color: theme.text
                            background: Rectangle {
                                color: theme.surface
                                border.color: theme.borderMuted
                                border.width: 1
                            }
                            onAccepted: {
                                if (text.trim()) {
                                    backend.openConversation(text.trim())
                                    text = ""
                                }
                            }
                        }
                        Button {
                            text: "Open"
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: {
                                if (newPeerField.text.trim()) {
                                    backend.openConversation(newPeerField.text.trim())
                                    newPeerField.text = ""
                                }
                            }
                        }
                    }

                    Text {
                        text: "■ FRIENDS"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 90
                        clip: true
                        model: backend.friends
                        delegate: RowLayout {
                            width: ListView.view.width
                            height: 24
                            Button {
                                Layout.fillWidth: true
                                text: "★ " + (modelData.alias || modelData.peer_hash.slice(0, 12))
                                flat: true
                                font.pixelSize: 12
                                contentItem: Text {
                                    text: parent.text
                                    color: theme.text
                                    font: parent.font
                                    elide: Text.ElideRight
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: backend.openConversation(modelData.peer_hash)
                            }
                            Button {
                                text: "×"
                                flat: true
                                contentItem: Text {
                                    text: parent.text
                                    color: theme.textMuted
                                    font: parent.font
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: backend.removeFriend(modelData.peer_hash)
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderMuted }

                    Text {
                        text: "■ CONVERSATIONS"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 110
                        clip: true
                        model: backend.conversations
                        delegate: Button {
                            width: ListView.view.width
                            text: (modelData.display_name || modelData.peer_hash.slice(0, 12)) + " (" + modelData.message_count + ")"
                            flat: true
                            font.pixelSize: 12
                            contentItem: Text {
                                text: parent.text
                                color: theme.text
                                font: parent.font
                                elide: Text.ElideRight
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: backend.openConversation(modelData.peer_hash)
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderMuted }

                    Text {
                        text: "■ DISCOVERED PEERS"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.lxmfPeers
                        delegate: Button {
                            width: ListView.view.width
                            text: modelData.display_name || modelData.destination_hash.slice(0, 14)
                            flat: true
                            font.pixelSize: 12
                            contentItem: Text {
                                text: parent.text
                                color: theme.text
                                font: parent.font
                                elide: Text.ElideRight
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: backend.openConversation(modelData.destination_hash)
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderMuted }

                    Text {
                        text: "■ BLOCKED (" + backend.blocked.length + ")"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 10
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 60
                        clip: true
                        model: backend.blocked
                        delegate: RowLayout {
                            width: ListView.view.width
                            height: 22
                            Text {
                                Layout.fillWidth: true
                                text: modelData.peer_hash.slice(0, 14)
                                color: theme.textMuted
                                font.family: theme.monoFont
                                font.pixelSize: 10
                            }
                            Button {
                                text: "Unblock"
                                flat: true
                                font.pixelSize: 10
                                onClicked: backend.unblockPeer(modelData.peer_hash)
                            }
                        }
                    }
                }
            }

            // Right: Message Thread & Composer
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: theme.surface
                border.color: theme.border
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Text {
                            Layout.fillWidth: true
                            text: backend.activePeer ? ("PEER: " + backend.activePeer) : "Select a peer or enter an LXMF hash to start chatting."
                            elide: Text.ElideMiddle
                            color: theme.textMuted
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }

                        Button {
                            visible: backend.activePeer !== ""
                            text: "★ Friend"
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: backend.addFriend(backend.activePeer, "")
                        }

                        Button {
                            visible: backend.activePeer !== ""
                            text: "Block"
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: backend.blockPeer(backend.activePeer)
                        }

                        Button {
                            visible: backend.activePeer !== ""
                            text: "Clear"
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            onClicked: backend.clearConversation(backend.activePeer)
                        }
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: backend.messages
                        delegate: Rectangle {
                            width: ListView.view.width
                            implicitHeight: msgCol.implicitHeight + 12
                            color: modelData.direction === "out" ? theme.surfaceAlt : theme.bg
                            border.color: modelData.status === "timeout" || modelData.status === "failed" ? theme.err : (modelData.direction === "out" ? theme.accent : theme.borderMuted)
                            border.width: 1

                            ColumnLayout {
                                id: msgCol
                                anchors.fill: parent
                                anchors.margins: 6
                                spacing: 2

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.direction === "out"
                                            ? ("YOU [" + (modelData.status === "timeout" ? "timed out after 5m" : (modelData.status || "")) + "]")
                                            : "PEER"
                                        color: (modelData.status === "timeout" || modelData.status === "failed") ? theme.err : theme.textMuted
                                        font.family: theme.monoFont
                                        font.pixelSize: 9
                                        font.bold: true
                                    }
                                    Button {
                                        visible: modelData.direction === "out" && modelData.status === "sending"
                                        text: "Cancel"
                                        flat: true
                                        font.pixelSize: 9
                                        onClicked: backend.cancelLxmfMessage(modelData.id)
                                    }
                                    Button {
                                        visible: modelData.direction === "out" && (modelData.status === "failed" || modelData.status === "timeout" || modelData.status === "cancelled")
                                        text: "Retry"
                                        flat: true
                                        font.pixelSize: 9
                                        onClicked: backend.retryLxmfMessage(modelData.id)
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    text: modelData.content || ""
                                    color: theme.text
                                    font.family: theme.monoFont
                                    font.pixelSize: 12
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        enabled: backend.activePeer !== ""

                        TextField {
                            id: msgInput
                            Layout.fillWidth: true
                            placeholderText: "Type an LXMF message..."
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
                                    backend.sendLxmfMessage(backend.activePeer, text)
                                    text = ""
                                }
                            }
                        }

                        Button {
                            text: "Send"
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            onClicked: {
                                if (msgInput.text.trim()) {
                                    backend.sendLxmfMessage(backend.activePeer, msgInput.text)
                                    msgInput.text = ""
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
