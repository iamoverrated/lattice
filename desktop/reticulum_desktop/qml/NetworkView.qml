import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RetroWindow {
    id: netRoot
    title: "□ RETICULUM NETWORK // DIAGNOSTICS & INTERFACE WIZARD"

    signal browseNode(string address)

    property string pathFilterMode: "all" // "all" | "direct" | "multihop" | "prop"
    property string pathSearch: ""
    property string wizardNotice: ""

    function formatBytes(b) {
        var n = Number(b || 0)
        if (n < 1024) return n + " B"
        if (n < 1048576) return (n / 1024).toFixed(1) + " KB"
        if (n < 1073741824) return (n / 1048576).toFixed(1) + " MB"
        return (n / 1073741824).toFixed(2) + " GB"
    }

    function filteredPaths() {
        var all = (backend.rnsDiagnostics && backend.rnsDiagnostics.paths) || []
        var q = netRoot.pathSearch.trim().toLowerCase()
        var out = []
        for (var i = 0; i < all.length; i++) {
            var p = all[i]
            if (netRoot.pathFilterMode === "direct" && !p.is_direct) continue
            if (netRoot.pathFilterMode === "multihop" && p.is_direct) continue
            if (netRoot.pathFilterMode === "prop" && p.aspect !== "lxmf.propagation") continue
            if (q) {
                var hay = ((p.display_name || "") + " " + (p.destination_hash || "") + " " + (p.interface || "")).toLowerCase()
                if (hay.indexOf(q) === -1) continue
            }
            out.push(p)
        }
        return out
    }

    function rttForDest(destHash) {
        var links = (backend.rnsDiagnostics && backend.rnsDiagnostics.links) || []
        for (var i = 0; i < links.length; i++) {
            if (links[i].destination_hash === destHash && links[i].rtt_ms !== null && links[i].rtt_ms !== undefined) {
                return links[i].rtt_ms + " ms"
            }
        }
        return ""
    }

    onVisibleChanged: {
        if (visible) {
            backend.fetchDiagnostics()
            backend.fetchInterfacesConfig()
            backend.fetchNodeHost()
        }
    }

    Timer {
        interval: 4000
        repeat: true
        running: netRoot.visible
        onTriggered: backend.fetchDiagnostics()
    }

    Connections {
        target: backend
        function onInterfaceConfigSaved(restartRequired) {
            netRoot.wizardNotice = restartRequired
                ? "Interface config saved. Restart rnsd/Lattice to apply changes."
                : "Interface saved and activated live!"
        }
    }

    headerActions: [
        RetroButton {
            theme: netRoot.theme
            variant: "titlebar"
            text: "NODE HOST" + ((backend.nodeHostStatus && backend.nodeHostStatus.running) ? " (ON)" : "")
            onClicked: nodeHostDialog.openHost()
        },
        RetroButton {
            theme: netRoot.theme
            variant: "titlebar"
            text: "REFRESH"
            onClicked: {
                backend.fetchDiagnostics()
                backend.fetchInterfacesConfig()
                backend.fetchNodeHost()
            }
        },
        RetroButton {
            theme: netRoot.theme
            variant: "titlebar"
            text: "+ INTERFACE WIZARD"
            onClicked: wizardDialog.openNew()
        }
    ]

    // Personal NomadNet Node Hosting Dialog
    Dialog {
        id: nodeHostDialog
        title: "PERSONAL NODE HOSTING // NOMADNET"
        modal: true
        anchors.centerIn: parent
        width: 560
        height: 440

        function openHost() {
            backend.fetchNodeHost()
            var s = backend.nodeHostStatus || ({})
            hostEnabledCheck.checked = !!s.enabled
            hostNameInput.text = s.node_name || "Lattice Node"
            hostPagesInput.text = s.pages_dir || ""
            hostFilesInput.text = s.files_dir || ""
            open()
        }

        background: Item {
            Rectangle {
                anchors.fill: nhFrame
                anchors.leftMargin: 3
                anchors.topMargin: 3
                anchors.rightMargin: -3
                anchors.bottomMargin: -3
                color: netRoot.theme.border
                opacity: 0.85
            }
            Rectangle {
                id: nhFrame
                anchors.fill: parent
                color: netRoot.theme.surface
                border.color: netRoot.theme.border
                border.width: 1
            }
        }

        header: RetroTitleBar {
            theme: netRoot.theme
            title: "■ PERSONAL NOMADNET NODE HOSTING"
            barHeight: 30
        }

        contentItem: ColumnLayout {
            width: nodeHostDialog.availableWidth
            spacing: 10

            RetroCheckBox {
                id: hostEnabledCheck
                theme: netRoot.theme
                Layout.fillWidth: true
                text: "Enable Personal NomadNet Node (serve .mu pages & files directly from Lattice)"
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text { text: "Node Name:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                RetroTextField { id: hostNameInput; theme: netRoot.theme; Layout.fillWidth: true; Layout.preferredWidth: 0; Layout.minimumWidth: 0; font.pixelSize: 11 }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text { text: "Pages (.mu):"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                RetroTextField { id: hostPagesInput; theme: netRoot.theme; Layout.fillWidth: true; Layout.preferredWidth: 0; Layout.minimumWidth: 0; font.pixelSize: 11 }
                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    text: "OPEN"
                    onClicked: backend.openLocalFolder(hostPagesInput.text || ((backend.nodeHostStatus && backend.nodeHostStatus.pages_dir) || ""))
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text { text: "Files Dir:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                RetroTextField { id: hostFilesInput; theme: netRoot.theme; Layout.fillWidth: true; Layout.preferredWidth: 0; Layout.minimumWidth: 0; font.pixelSize: 11 }
                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    text: "OPEN"
                    onClicked: backend.openLocalFolder(hostFilesInput.text || ((backend.nodeHostStatus && backend.nodeHostStatus.files_dir) || ""))
                }
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: nhStatusCol.implicitHeight + 16
                color: netRoot.theme.surfaceAlt
                border.color: netRoot.theme.borderMuted
                border.width: 1

                ColumnLayout {
                    id: nhStatusCol
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    Text {
                        readonly property var st: backend.nodeHostStatus || ({})
                        text: "STATUS: " + (st.running ? ("RUNNING (" + (st.page_count || 0) + " pages, " + (st.file_count || 0) + " files)") : "STOPPED")
                        color: st.running ? netRoot.theme.ok : netRoot.theme.textMuted
                        font.family: netRoot.theme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }

                    Text {
                        Layout.fillWidth: true
                        elide: Text.ElideMiddle
                        text: "NODE HASH: " + ((backend.nodeHostStatus && backend.nodeHostStatus.destination_hash) || "(enable node to generate)")
                        color: netRoot.theme.text
                        font.family: netRoot.theme.monoFont
                        font.pixelSize: 11
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        RetroButton {
                            theme: netRoot.theme
                            compact: true
                            enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.destination_hash))
                            text: "COPY HASH"
                            onClicked: backend.copyToClipboard(backend.nodeHostStatus.destination_hash)
                        }
                        RetroButton {
                            theme: netRoot.theme
                            compact: true
                            enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.running && backend.nodeHostStatus.destination_hash))
                            text: "BROWSE MY NODE"
                            onClicked: {
                                nodeHostDialog.close()
                                netRoot.browseNode(backend.nodeHostStatus.destination_hash + ":/page/index.mu")
                            }
                        }
                        RetroButton {
                            theme: netRoot.theme
                            compact: true
                            text: "EDIT PAGES (.mu)"
                            onClicked: pageEditorDialog.openEditor()
                        }
                        RetroButton {
                            theme: netRoot.theme
                            compact: true
                            enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.running))
                            text: "ANNOUNCE"
                            onClicked: backend.announceNodeHost()
                        }
                        Item { Layout.fillWidth: true }
                    }
                }
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Item { Layout.fillWidth: true }
                RetroButton { theme: netRoot.theme; text: "CLOSE"; onClicked: nodeHostDialog.close() }
                RetroButton {
                    theme: netRoot.theme
                    variant: "primary"
                    text: "SAVE & APPLY"
                    onClicked: {
                        backend.saveNodeHost(hostEnabledCheck.checked, hostNameInput.text, hostPagesInput.text, hostFilesInput.text)
                    }
                }
            }
        }
    }

    // Personal Node .mu Page Editor Dialog
    Dialog {
        id: pageEditorDialog
        title: "PAGE EDITOR // MICRON (.mu)"
        modal: true
        anchors.centerIn: parent
        width: 640
        height: 520

        property bool previewAfterSave: false

        function openEditor() {
            previewAfterSave = false
            backend.fetchNodeHostPages()
            var initial = (backend.nodeHostPages && backend.nodeHostPages.length > 0) ? backend.nodeHostPages[0] : "index.mu"
            pagePathInput.text = initial
            backend.loadNodeHostPage(initial)
            open()
        }

        Connections {
            target: backend
            function onNodeHostPageLoaded(path, content) {
                if (!pageEditorDialog.visible) return
                pagePathInput.text = path
                pageContentArea.text = content
            }
            function onNodeHostPageSaved(path) {
                if (!pageEditorDialog.visible) return
                pagePathInput.text = path
                if (pageEditorDialog.previewAfterSave) {
                    pageEditorDialog.previewAfterSave = false
                    var st = backend.nodeHostStatus || ({})
                    if (st.running && st.destination_hash) {
                        pageEditorDialog.close()
                        nodeHostDialog.close()
                        netRoot.browseNode(st.destination_hash + ":/page/" + path)
                    }
                }
            }
        }

        background: Item {
            Rectangle {
                anchors.fill: peFrame
                anchors.leftMargin: 3
                anchors.topMargin: 3
                anchors.rightMargin: -3
                anchors.bottomMargin: -3
                color: netRoot.theme.border
                opacity: 0.85
            }
            Rectangle {
                id: peFrame
                anchors.fill: parent
                color: netRoot.theme.surface
                border.color: netRoot.theme.border
                border.width: 1
            }
        }

        header: RetroTitleBar {
            theme: netRoot.theme
            title: "■ PERSONAL NODE // MICRON (.mu) PAGE EDITOR"
            barHeight: 30
        }

        contentItem: ColumnLayout {
            width: pageEditorDialog.availableWidth
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text { text: "Pages:"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                ComboBox {
                    id: pagePicker
                    Layout.preferredWidth: 180
                    model: backend.nodeHostPages || []
                    onActivated: function(idx) {
                        var p = textAt(idx)
                        if (p) {
                            pagePathInput.text = p
                            backend.loadNodeHostPage(p)
                        }
                    }
                }

                Text { text: "Path:"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                RetroTextField {
                    id: pagePathInput
                    theme: netRoot.theme
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    Layout.minimumWidth: 0
                    placeholderText: "index.mu"
                    font.pixelSize: 11
                }

                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    text: "LOAD"
                    onClicked: backend.loadNodeHostPage(pagePathInput.text)
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: netRoot.theme.surfaceAlt
                border.color: netRoot.theme.borderMuted
                border.width: 1

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 4
                    TextArea {
                        id: pageContentArea
                        color: netRoot.theme.text
                        font.family: netRoot.theme.monoFont
                        font.pixelSize: 12
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        background: Item {}
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.running && backend.nodeHostStatus.destination_hash))
                    text: "SAVE & PREVIEW"
                    onClicked: {
                        pageEditorDialog.previewAfterSave = true
                        backend.saveNodeHostPage(pagePathInput.text, pageContentArea.text)
                    }
                }
                Item { Layout.fillWidth: true }
                RetroButton { theme: netRoot.theme; text: "CLOSE"; onClicked: pageEditorDialog.close() }
                RetroButton {
                    theme: netRoot.theme
                    variant: "primary"
                    text: "SAVE PAGE"
                    onClicked: {
                        pageEditorDialog.previewAfterSave = false
                        backend.saveNodeHostPage(pagePathInput.text, pageContentArea.text)
                    }
                }
            }
        }
    }

    // Guided Interface & RNode Wizard Dialog
    Dialog {
        id: wizardDialog
        title: "INTERFACE WIZARD // RNS"
        modal: true
        anchors.centerIn: parent
        width: 580
        height: 540

        property string selectedType: "TCPClientInterface"

        function openNew() {
            selectedType = "TCPClientInterface"
            ifaceNameInput.text = "RNS Testnet Amsterdam"
            hostInput.text = "amsterdam.connect.reticulum.network"
            portInput.text = "4965"
            listenIpInput.text = "0.0.0.0"
            listenPortInput.text = "4242"
            serialPortInput.text = "/dev/ttyUSB0"
            freqInput.text = "915000000"
            bwInput.text = "125000"
            sfInput.text = "8"
            crInput.text = "5"
            txInput.text = "14"
            enabledBox.checked = true
            open()
        }

        background: Item {
            Rectangle {
                anchors.fill: wizFrame
                anchors.leftMargin: 3
                anchors.topMargin: 3
                anchors.rightMargin: -3
                anchors.bottomMargin: -3
                color: netRoot.theme.border
                opacity: 0.85
            }
            Rectangle {
                id: wizFrame
                anchors.fill: parent
                color: netRoot.theme.surface
                border.color: netRoot.theme.border
                border.width: 1
            }
        }

        header: RetroTitleBar {
            theme: netRoot.theme
            title: "■ GUIDED INTERFACE & RNODE WIZARD"
            barHeight: 30
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text {
                text: "1. SELECT INTERFACE TYPE"
                color: netRoot.theme.textMuted
                font.family: netRoot.theme.monoFont
                font.pixelSize: 10
                font.bold: true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: [
                        { label: "AUTO (LAN)", type: "AutoInterface", defName: "Default Interface" },
                        { label: "TCP CLIENT", type: "TCPClientInterface", defName: "TCP Client" },
                        { label: "TCP SERVER", type: "TCPServerInterface", defName: "TCP Server" },
                        { label: "RNODE (LORA)", type: "RNodeInterface", defName: "RNode LoRa" }
                    ]
                    delegate: RetroButton {
                        theme: netRoot.theme
                        variant: "tab"
                        compact: true
                        active: wizardDialog.selectedType === modelData.type
                        text: modelData.label
                        onClicked: {
                            wizardDialog.selectedType = modelData.type
                            ifaceNameInput.text = modelData.defName
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text { text: "Name:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                RetroTextField { id: ifaceNameInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                RetroCheckBox { id: enabledBox; theme: netRoot.theme; text: "Enabled"; checked: true }
            }

            // AutoInterface info
            Rectangle {
                visible: wizardDialog.selectedType === "AutoInterface"
                Layout.fillWidth: true
                implicitHeight: 54
                color: netRoot.theme.surfaceAlt
                border.color: netRoot.theme.borderMuted
                Text {
                    anchors.fill: parent
                    anchors.margins: 8
                    wrapMode: Text.Wrap
                    color: netRoot.theme.textMuted
                    font.pixelSize: 11
                    text: "AutoInterface discovers peers automatically on your local LAN / Wi-Fi using multicast — zero IP configuration needed."
                }
            }

            // TCPClientInterface fields + Community Entry Points
            ColumnLayout {
                visible: wizardDialog.selectedType === "TCPClientInterface"
                Layout.fillWidth: true
                spacing: 8

                Text {
                    text: "COMMUNITY ENTRY POINTS (CLICK TO FILL):"
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                    font.bold: true
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: (backend.rnsInterfacesConfig && backend.rnsInterfacesConfig.presets) || []
                        delegate: RetroButton {
                            theme: netRoot.theme
                            compact: true
                            text: modelData.name
                            onClicked: {
                                ifaceNameInput.text = modelData.name
                                hostInput.text = modelData.target_host
                                portInput.text = String(modelData.target_port)
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: "Target Host:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: hostInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: "Target Port:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: portInput; theme: netRoot.theme; Layout.preferredWidth: 120; font.pixelSize: 11 }
                    Item { Layout.fillWidth: true }
                }
            }

            // TCPServerInterface fields
            ColumnLayout {
                visible: wizardDialog.selectedType === "TCPServerInterface"
                Layout.fillWidth: true
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: "Listen IP:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: listenIpInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: "Listen Port:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: listenPortInput; theme: netRoot.theme; Layout.preferredWidth: 120; font.pixelSize: 11 }
                    Item { Layout.fillWidth: true }
                }
            }

            // RNodeInterface fields
            ColumnLayout {
                visible: wizardDialog.selectedType === "RNodeInterface"
                Layout.fillWidth: true
                spacing: 8

                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    visible: ((backend.rnsInterfacesConfig && backend.rnsInterfacesConfig.serial_ports) || []).length > 0
                    Repeater {
                        model: (backend.rnsInterfacesConfig && backend.rnsInterfacesConfig.serial_ports) || []
                        delegate: RetroButton {
                            theme: netRoot.theme
                            compact: true
                            text: modelData.device
                            onClicked: serialPortInput.text = modelData.device
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: "Serial Port:"; Layout.preferredWidth: 110; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: serialPortInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: 4
                    columnSpacing: 8
                    rowSpacing: 6
                    Text { text: "Freq (Hz):"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: freqInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                    Text { text: "BW (Hz):"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: bwInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }

                    Text { text: "SF (7-12):"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: sfInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                    Text { text: "CR (5-8):"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: crInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }

                    Text { text: "TX (dBm):"; color: netRoot.theme.text; font.family: netRoot.theme.monoFont; font.pixelSize: 11 }
                    RetroTextField { id: txInput; theme: netRoot.theme; Layout.fillWidth: true; font.pixelSize: 11 }
                }
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                RetroButton { theme: netRoot.theme; text: "CANCEL"; onClicked: wizardDialog.close() }
                RetroButton {
                    theme: netRoot.theme
                    variant: "primary"
                    text: "SAVE INTERFACE"
                    onClicked: {
                        var fields = {}
                        if (wizardDialog.selectedType === "TCPClientInterface") {
                            fields = { target_host: hostInput.text.trim(), target_port: portInput.text.trim() }
                        } else if (wizardDialog.selectedType === "TCPServerInterface") {
                            fields = { listen_ip: listenIpInput.text.trim(), listen_port: listenPortInput.text.trim() }
                        } else if (wizardDialog.selectedType === "RNodeInterface") {
                            fields = {
                                port: serialPortInput.text.trim(),
                                frequency: freqInput.text.trim(),
                                bandwidth: bwInput.text.trim(),
                                spreadingfactor: sfInput.text.trim(),
                                codingrate: crInput.text.trim(),
                                txpower: txInput.text.trim()
                            }
                        }
                        backend.saveInterfaceConfig(ifaceNameInput.text.trim(), wizardDialog.selectedType, enabledBox.checked, fields)
                        wizardDialog.close()
                    }
                }
            }
        }
    }

    // Diagnostics & rnsd Mode Banner
    Rectangle {
        Layout.fillWidth: true
        Layout.margins: 10
        implicitHeight: diagCol.implicitHeight + 16
        color: netRoot.theme.surfaceAlt
        border.color: (backend.rnsDiagnostics && backend.rnsDiagnostics.error) ? netRoot.theme.err : netRoot.theme.borderMuted
        border.width: 1

        ColumnLayout {
            id: diagCol
            anchors.fill: parent
            anchors.margins: 8
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    height: 22
                    implicitWidth: modeLbl.implicitWidth + 14
                    color: "transparent"
                    border.color: {
                        var m = (backend.rnsDiagnostics && backend.rnsDiagnostics.mode) || "offline"
                        return m === "offline" ? netRoot.theme.err : netRoot.theme.ok
                    }
                    Text {
                        id: modeLbl
                        anchors.centerIn: parent
                        text: {
                            var m = (backend.rnsDiagnostics && backend.rnsDiagnostics.mode) || "offline"
                            if (m === "shared_rnsd") return "MODE: SHARED RNSD"
                            if (m === "standalone") return "MODE: STANDALONE"
                            return "MODE: OFFLINE"
                        }
                        color: {
                            var m = (backend.rnsDiagnostics && backend.rnsDiagnostics.mode) || "offline"
                            return m === "offline" ? netRoot.theme.err : netRoot.theme.ok
                        }
                        font.family: netRoot.theme.monoFont
                        font.pixelSize: 10
                        font.bold: true
                    }
                }

                Text {
                    text: "TRANSPORT: " + ((backend.rnsDiagnostics && backend.rnsDiagnostics.transport_enabled) ? "ON" : "OFF")
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                    font.bold: true
                }

                Text {
                    text: "LINKS: " + (((backend.rnsDiagnostics && backend.rnsDiagnostics.links) || []).length)
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                    font.bold: true
                }

                Text {
                    Layout.fillWidth: true
                    elide: Text.ElideMiddle
                    text: "CONFIG: " + ((backend.rnsDiagnostics && backend.rnsDiagnostics.config_path) || "")
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                }
            }

            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: (backend.rnsDiagnostics && backend.rnsDiagnostics.diagnostic_hint) || "Loading Reticulum diagnostics..."
                color: (backend.rnsDiagnostics && backend.rnsDiagnostics.error) ? netRoot.theme.err : netRoot.theme.text
                font.pixelSize: 11
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                readonly property var hostSt: backend.nodeHostStatus || ({})

                Text {
                    text: "PERSONAL NODE: " + (parent.hostSt.running ? "RUNNING" : "STOPPED")
                    color: parent.hostSt.running ? netRoot.theme.ok : netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                    font.bold: true
                }

                Text {
                    Layout.fillWidth: true
                    elide: Text.ElideMiddle
                    text: "NODE HASH: " + (parent.hostSt.destination_hash || "(enable in Node Host to generate)")
                    color: parent.hostSt.destination_hash ? netRoot.theme.text : netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 10
                }

                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.destination_hash))
                    text: "COPY HASH"
                    onClicked: backend.copyToClipboard(backend.nodeHostStatus.destination_hash)
                }

                RetroButton {
                    theme: netRoot.theme
                    compact: true
                    enabled: !!((backend.nodeHostStatus && backend.nodeHostStatus.running && backend.nodeHostStatus.destination_hash))
                    text: "BROWSE"
                    onClicked: netRoot.browseNode(backend.nodeHostStatus.destination_hash + ":/page/index.mu")
                }
            }

            Text {
                visible: netRoot.wizardNotice !== ""
                Layout.fillWidth: true
                text: netRoot.wizardNotice
                color: netRoot.theme.ok
                font.family: netRoot.theme.monoFont
                font.pixelSize: 11
                font.bold: true
            }
        }
    }

    // Two-column workspace: Left = Live & Configured Interfaces, Right = Path / Topology Inspector
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 10
        Layout.rightMargin: 10
        Layout.bottomMargin: 10
        spacing: 10

        // Left Column: Interfaces
        ColumnLayout {
            Layout.preferredWidth: 440
            Layout.fillHeight: true
            spacing: 8

            Text {
                text: "■ LIVE INTERFACES & TRAFFIC"
                color: netRoot.theme.textMuted
                font.family: netRoot.theme.monoFont
                font.pixelSize: 11
                font.bold: true
            }

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                clip: true
                spacing: 4
                model: (backend.rnsDiagnostics && backend.rnsDiagnostics.interfaces) || []
                delegate: Rectangle {
                    width: ListView.view.width
                    height: 48
                    color: netRoot.theme.surfaceAlt
                    border.color: netRoot.theme.borderMuted
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 8

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: modelData.name || "Interface"
                                elide: Text.ElideRight
                                color: netRoot.theme.text
                                font.bold: true
                                font.pixelSize: 12
                            }
                            Text {
                                text: (modelData.type || "") + "  •  RX " + netRoot.formatBytes(modelData.rxb) + "  •  TX " + netRoot.formatBytes(modelData.txb)
                                elide: Text.ElideRight
                                color: netRoot.theme.textMuted
                                font.family: netRoot.theme.monoFont
                                font.pixelSize: 10
                            }
                        }

                        Text {
                            text: modelData.online ? "ONLINE" : "OFFLINE"
                            color: modelData.online ? netRoot.theme.ok : netRoot.theme.err
                            font.family: netRoot.theme.monoFont
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: "■ CONFIGURED INTERFACES (INI)"
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 11
                    font.bold: true
                }
                RetroButton {
                    theme: netRoot.theme
                    variant: "primary"
                    compact: true
                    text: "+ ADD"
                    onClicked: wizardDialog.openNew()
                }
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: (backend.rnsInterfacesConfig && backend.rnsInterfacesConfig.interfaces) || []
                delegate: Rectangle {
                    width: ListView.view.width
                    height: 48
                    color: netRoot.theme.surfaceAlt
                    border.color: netRoot.theme.borderMuted
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 6

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: modelData.name || ""
                                elide: Text.ElideRight
                                color: netRoot.theme.text
                                font.bold: true
                                font.pixelSize: 12
                            }
                            Text {
                                text: (modelData.type || "") + (modelData.enabled ? " • ENABLED" : " • DISABLED")
                                color: modelData.enabled ? netRoot.theme.ok : netRoot.theme.textMuted
                                font.family: netRoot.theme.monoFont
                                font.pixelSize: 10
                            }
                        }

                        RetroButton {
                            theme: netRoot.theme
                            compact: true
                            text: modelData.enabled ? "DISABLE" : "ENABLE"
                            onClicked: backend.saveInterfaceConfig(modelData.name, modelData.type, !modelData.enabled, modelData.fields || ({}))
                        }

                        RetroButton {
                            theme: netRoot.theme
                            variant: "danger"
                            compact: true
                            text: "DEL"
                            onClicked: backend.deleteInterfaceConfig(modelData.name)
                        }
                    }
                }
            }
        }

        // Right Column: Path & Topology Inspector
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    text: "■ PATHS & TOPOLOGY"
                    color: netRoot.theme.textMuted
                    font.family: netRoot.theme.monoFont
                    font.pixelSize: 11
                    font.bold: true
                }

                Item { Layout.fillWidth: true }

                Repeater {
                    model: [
                        { label: "ALL", key: "all" },
                        { label: "DIRECT (1H)", key: "direct" },
                        { label: "MULTI-HOP", key: "multihop" },
                        { label: "PROP", key: "prop" }
                    ]
                    delegate: RetroButton {
                        theme: netRoot.theme
                        variant: "tab"
                        compact: true
                        active: netRoot.pathFilterMode === modelData.key
                        text: modelData.label
                        onClicked: netRoot.pathFilterMode = modelData.key
                    }
                }
            }

            RetroTextField {
                theme: netRoot.theme
                Layout.fillWidth: true
                placeholderText: "Filter paths by node name, hash, or interface..."
                font.pixelSize: 11
                onTextChanged: netRoot.pathSearch = text
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: netRoot.filteredPaths()
                delegate: Rectangle {
                    width: ListView.view.width
                    height: 46
                    color: netRoot.theme.surfaceAlt
                    border.color: netRoot.theme.borderMuted
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: modelData.display_name || modelData.destination_hash
                                elide: Text.ElideMiddle
                                color: netRoot.theme.text
                                font.family: modelData.display_name ? "" : netRoot.theme.monoFont
                                font.bold: true
                                font.pixelSize: 12
                            }
                            Text {
                                text: modelData.destination_hash + (modelData.interface ? ("  •  via " + modelData.interface) : "")
                                elide: Text.ElideMiddle
                                color: netRoot.theme.textMuted
                                font.family: netRoot.theme.monoFont
                                font.pixelSize: 10
                            }
                        }

                        Text {
                            visible: modelData.aspect === "lxmf.propagation"
                            text: "PROP"
                            color: netRoot.theme.accent
                            font.family: netRoot.theme.monoFont
                            font.pixelSize: 10
                            font.bold: true
                        }

                        Text {
                            text: {
                                var rtt = netRoot.rttForDest(modelData.destination_hash)
                                return (modelData.is_direct ? "DIRECT 1H" : (modelData.hops + "H")) + (rtt ? (" • " + rtt) : "")
                            }
                            color: modelData.is_direct ? netRoot.theme.ok : netRoot.theme.textMuted
                            font.family: netRoot.theme.monoFont
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }
                }
            }
        }
    }
}
