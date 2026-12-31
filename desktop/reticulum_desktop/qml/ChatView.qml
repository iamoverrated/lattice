import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

RetroWindow {
    id: chatRoot
    title: "□ LXMF MESSAGING // COMMUNITY LAYER"

    property string pendingAttachmentUrl: ""
    property string pendingAttachmentName: ""

    IdentityDialog {
        id: identityDialog
        theme: chatRoot.theme
    }

    FileDialog {
        id: attachDialog
        fileMode: FileDialog.OpenFile
        onAccepted: {
            chatRoot.pendingAttachmentUrl = String(selectedFile)
            var parts = chatRoot.pendingAttachmentUrl.split("/")
            chatRoot.pendingAttachmentName = parts[parts.length - 1] || "attachment"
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

            RetroButton {
                theme: chatRoot.theme
                compact: true
                text: "ID / QR"
                onClicked: identityDialog.open()
            }

            RetroButton {
                theme: chatRoot.theme
                compact: true
                text: "COPY"
                onClicked: backend.copyToClipboard(backend.lxmfAddress)
            }

            RetroButton {
                theme: chatRoot.theme
                compact: true
                text: "ANNOUNCE"
                onClicked: backend.announceLxmf()
            }

            RetroTextField {
                id: propField
                theme: chatRoot.theme
                mutedBorder: true
                Layout.preferredWidth: 190
                text: backend.propagationNode
                placeholderText: "Propagation node hash (optional)"
                font.pixelSize: 10
                onAccepted: backend.setPropagationNode(text)
            }

            RetroButton {
                theme: chatRoot.theme
                compact: true
                text: "SET PROP"
                onClicked: backend.setPropagationNode(propField.text)
            }

            RetroButton {
                theme: chatRoot.theme
                variant: "primary"
                compact: true
                enabled: backend.propagationNode !== ""
                text: "SYNC PROP"
                onClicked: backend.syncPropagationNode()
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
                        RetroTextField {
                            id: newPeerField
                            theme: chatRoot.theme
                            mutedBorder: true
                            Layout.fillWidth: true
                            placeholderText: "Peer LXMF hash..."
                            font.pixelSize: 11
                            onAccepted: {
                                if (text.trim()) {
                                    backend.openConversation(text.trim())
                                    text = ""
                                }
                            }
                        }
                        RetroButton {
                            theme: chatRoot.theme
                            compact: true
                            text: "OPEN"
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
                            RetroButton {
                                theme: chatRoot.theme
                                variant: "ghost"
                                compact: true
                                Layout.fillWidth: true
                                text: "★ " + (modelData.alias || modelData.peer_hash.slice(0, 12))
                                onClicked: backend.openConversation(modelData.peer_hash)
                            }
                            RetroButton {
                                theme: chatRoot.theme
                                variant: "ghost"
                                compact: true
                                text: "×"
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
                        delegate: RetroButton {
                            theme: chatRoot.theme
                            variant: "ghost"
                            compact: true
                            width: ListView.view.width
                            text: (modelData.display_name || modelData.peer_hash.slice(0, 12)) + " (" + modelData.message_count + ")"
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
                        delegate: RetroButton {
                            theme: chatRoot.theme
                            variant: "ghost"
                            compact: true
                            width: ListView.view.width
                            text: modelData.display_name || modelData.destination_hash.slice(0, 14)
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
                            RetroButton {
                                theme: chatRoot.theme
                                compact: true
                                text: "UNBLOCK"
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

                        Text {
                            visible: backend.activePeer !== "" && ((backend.peerStampCost && backend.peerStampCost.stamp_cost) || 0) > 0
                            text: "STAMP: " + ((backend.peerStampCost && backend.peerStampCost.stamp_cost) || 0)
                            color: theme.warn
                            font.family: theme.monoFont
                            font.pixelSize: 10
                            font.bold: true
                        }

                        RetroButton {
                            theme: chatRoot.theme
                            compact: true
                            visible: backend.activePeer !== ""
                            text: "★ FRIEND"
                            onClicked: backend.addFriend(backend.activePeer, "")
                        }

                        RetroButton {
                            theme: chatRoot.theme
                            variant: "danger"
                            compact: true
                            visible: backend.activePeer !== ""
                            text: "BLOCK"
                            onClicked: backend.blockPeer(backend.activePeer)
                        }

                        RetroButton {
                            theme: chatRoot.theme
                            compact: true
                            visible: backend.activePeer !== ""
                            text: "CLEAR"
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
                                        text: {
                                            var mode = modelData.delivery_mode ? (" • " + modelData.delivery_mode.toUpperCase()) : ""
                                            var stamp = (modelData.stamp_cost && modelData.stamp_cost > 0) ? (" • STAMP:" + modelData.stamp_cost) : ""
                                            if (modelData.direction === "out") {
                                                var st = modelData.status === "timeout" ? "timed out after 5m" : (modelData.status || "")
                                                return "YOU [" + st + mode + stamp + "]"
                                            }
                                            return "PEER" + mode + stamp
                                        }
                                        color: (modelData.status === "timeout" || modelData.status === "failed") ? theme.err : (modelData.status === "delivered" ? theme.ok : theme.textMuted)
                                        font.family: theme.monoFont
                                        font.pixelSize: 9
                                        font.bold: true
                                    }
                                    RetroButton {
                                        theme: chatRoot.theme
                                        variant: "danger"
                                        compact: true
                                        visible: modelData.direction === "out" && modelData.status === "sending"
                                        text: "CANCEL"
                                        onClicked: backend.cancelLxmfMessage(modelData.id)
                                    }
                                    RetroButton {
                                        theme: chatRoot.theme
                                        variant: "primary"
                                        compact: true
                                        visible: modelData.direction === "out" && (modelData.status === "failed" || modelData.status === "timeout" || modelData.status === "cancelled")
                                        text: "RETRY"
                                        onClicked: backend.retryLxmfMessage(modelData.id)
                                    }
                                }

                                Text {
                                    visible: (modelData.content || "") !== ""
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    text: modelData.content || ""
                                    color: theme.text
                                    font.family: theme.monoFont
                                    font.pixelSize: 12
                                }

                                Repeater {
                                    model: modelData.attachments || []
                                    delegate: ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4

                                        Image {
                                            visible: modelData.kind === "image"
                                            source: modelData.kind === "image" ? (backend.serverUrl + modelData.url) : ""
                                            fillMode: Image.PreserveAspectFit
                                            Layout.maximumWidth: 280
                                            Layout.maximumHeight: 180
                                            asynchronous: true
                                        }

                                        RowLayout {
                                            spacing: 6
                                            Text {
                                                text: "[" + (modelData.kind || "file").toUpperCase() + "] " + (modelData.name || "attachment")
                                                color: chatRoot.theme.textMuted
                                                font.family: chatRoot.theme.monoFont
                                                font.pixelSize: 10
                                            }
                                            RetroButton {
                                                theme: chatRoot.theme
                                                compact: true
                                                text: "OPEN"
                                                onClicked: backend.openAttachmentUrl(modelData.url)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        visible: chatRoot.pendingAttachmentUrl !== ""
                        Layout.fillWidth: true
                        spacing: 6
                        Text {
                            Layout.fillWidth: true
                            text: "ATTACHED: " + chatRoot.pendingAttachmentName
                            elide: Text.ElideMiddle
                            color: chatRoot.theme.accent
                            font.family: chatRoot.theme.monoFont
                            font.pixelSize: 10
                            font.bold: true
                        }
                        RetroButton {
                            theme: chatRoot.theme
                            variant: "danger"
                            compact: true
                            text: "×"
                            onClicked: {
                                chatRoot.pendingAttachmentUrl = ""
                                chatRoot.pendingAttachmentName = ""
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        enabled: backend.activePeer !== ""

                        RetroButton {
                            theme: chatRoot.theme
                            compact: true
                            text: "+ ATTACH"
                            onClicked: attachDialog.open()
                        }

                        RetroTextField {
                            id: msgInput
                            theme: chatRoot.theme
                            Layout.fillWidth: true
                            placeholderText: "Type an LXMF message..."
                            onAccepted: {
                                if (text.trim() || chatRoot.pendingAttachmentUrl !== "") {
                                    backend.sendLxmfMessageWithAttachment(backend.activePeer, text, chatRoot.pendingAttachmentUrl)
                                    text = ""
                                    chatRoot.pendingAttachmentUrl = ""
                                    chatRoot.pendingAttachmentName = ""
                                }
                            }
                        }

                        RetroButton {
                            theme: chatRoot.theme
                            variant: "primary"
                            text: "SEND"
                            onClicked: {
                                if (msgInput.text.trim() || chatRoot.pendingAttachmentUrl !== "") {
                                    backend.sendLxmfMessageWithAttachment(backend.activePeer, msgInput.text, chatRoot.pendingAttachmentUrl)
                                    msgInput.text = ""
                                    chatRoot.pendingAttachmentUrl = ""
                                    chatRoot.pendingAttachmentName = ""
                                }
                            }
                        }
                    }
                }
            }
        }
}
