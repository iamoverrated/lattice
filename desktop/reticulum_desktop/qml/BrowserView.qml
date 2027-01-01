import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RetroWindow {
    id: browserRoot
    signal queueFile(string address)

    title: "□ MICRON VIEWER // NATIVE QML RENDERER"

    property var tabs: [{ title: "New Tab", address: "", ast: [], raw: "", meta: "", showRaw: false, stack: [], stackIdx: -1 }]
    property int activeIdx: 0
    property string railFilter: ""
    property var formValues: ({})
    property string pendingRefreshTarget: ""
    property var linkRegistry: ({})

    Timer {
        id: autoRefreshTimer
        repeat: false
        onTriggered: {
            if (browserRoot.visible && browserRoot.pendingRefreshTarget !== "") {
                var target = browserRoot.pendingRefreshTarget
                var tab = browserRoot.activeTab()
                var entry = (tab && tab.stack && tab.stack[tab.stackIdx]) || ({})
                browserRoot.navigateActive(target, false, entry.formData || null, true)
            }
        }
    }

    function escHtml(s) {
        return String(s || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
    }

    function buildRenderBlocks(ast) {
        var out = []
        var htmlBuf = []
        var links = ({})
        var linkSeq = 0

        function flushHtml() {
            if (htmlBuf.length > 0) {
                out.push({ type: "rich", html: htmlBuf.join("") })
                htmlBuf = []
            }
        }

        function runsToHtml(runs) {
            var parts = []
            for (var j = 0; j < (runs || []).length; j++) {
                var r = runs[j]
                if (r.kind === "link") {
                    var key = "mu://" + (linkSeq++)
                    links[key] = r
                    parts.push('<a href="' + key + '" style="color:' + theme.accent + ';text-decoration:underline;">' + escHtml(r.label || r.target) + '</a>')
                } else {
                    var txt = escHtml(r.text || "").replace(/ /g, "&nbsp;")
                    var fg = theme.safeFg(r.fg, r.bg)
                    var style = "color:" + fg + ";"
                    if (r.bg) style += "background-color:" + r.bg + ";"
                    if (r.bold) style += "font-weight:bold;"
                    if (r.italic) style += "font-style:italic;"
                    if (r.underline) style += "text-decoration:underline;"
                    parts.push('<span style="' + style + '">' + txt + '</span>')
                }
            }
            return parts.join("")
        }

        for (var i = 0; i < (ast || []).length; i++) {
            var b = ast[i]
            if (b.type === "refresh") continue
            if (b.type === "hr") {
                htmlBuf.push("<hr/>")
            } else if (b.type === "spacer") {
                htmlBuf.push("<p style='margin:6px 0;'>&nbsp;</p>")
            } else if (b.type === "pre") {
                htmlBuf.push("<pre style='background-color:" + theme.surfaceAlt + ";padding:8px;'>" + escHtml(b.text || "") + "</pre>")
            } else if (b.type === "heading") {
                var tag = b.level === 1 ? "h1" : (b.level === 2 ? "h2" : "h3")
                htmlBuf.push("<" + tag + " style='margin:8px 0 4px 0;'>" + runsToHtml(b.runs) + "</" + tag + ">")
            } else if (b.type === "line") {
                var hasField = false
                for (var k = 0; k < (b.runs || []).length; k++) {
                    if (b.runs[k].kind === "field") { hasField = true; break }
                }
                if (hasField) {
                    flushHtml()
                    out.push(b)
                } else {
                    var pad = (b.indent || 0) * 14
                    var align = b.align || "left"
                    var content = runsToHtml(b.runs)
                    htmlBuf.push("<p style='margin:1px 0;padding-left:" + pad + "px;' align='" + align + "'>" + (content || "&nbsp;") + "</p>")
                }
            }
        }
        flushHtml()
        linkRegistry = links
        return out
    }

    function handleLinkClick(href) {
        var r = linkRegistry[href]
        if (!r) return
        if (r.target && String(r.target).toLowerCase().indexOf("lxmf://") === 0) {
            if (backend.openLxmfUri(r.target)) return
        }
        if (r.external) {
            backend.openExternalUrl(r.target)
        } else if (r.is_file) {
            browserRoot.queueFile(r.target)
        } else {
            var fd = r.fields ? browserRoot.collectFields(r.fields) : null
            browserRoot.navigateActive(r.target, true, fd, !!fd)
        }
    }

    function activeTab() {
        return tabs[activeIdx] || tabs[0]
    }

    function openAddress(address, newTab, formData) {
        var cur = activeTab()
        var isEmpty = cur && !cur.address && cur.stack.length === 0
        if (newTab && !isEmpty) {
            tabs = tabs.concat([{ title: "Loading...", address: address, ast: [], raw: "", meta: "", showRaw: false, stack: [], stackIdx: -1 }])
            activeIdx = tabs.length - 1
        }
        navigateActive(address, true, formData || null, false)
    }

    function navigateActive(address, pushHist, formData, refresh) {
        autoRefreshTimer.stop()
        pendingRefreshTarget = ""
        var clean = (address || "").trim()
        if (!clean) return
        if (clean.toLowerCase().indexOf("lxmf://") === 0 && backend.openLxmfUri(clean)) {
            return
        }
        var copy = tabs.slice()
        var tab = Object.assign({}, copy[activeIdx])
        tab.address = clean
        tab.meta = "Fetching over Reticulum..."
        if (pushHist) {
            tab.stack = tab.stack.slice(0, tab.stackIdx + 1)
            tab.stack.push({ address: clean, formData: formData })
            tab.stackIdx = tab.stack.length - 1
        }
        copy[activeIdx] = tab
        tabs = copy
        formValues = ({})
        backend.browse(clean, formData || ({}), !!refresh)
    }

    function collectFields(fieldsSpec) {
        var data = ({})
        var tokens = (fieldsSpec || "").split("|")
        for (var i = 0; i < tokens.length; i++) {
            var tok = tokens[i].trim()
            if (!tok) continue
            var eq = tok.indexOf("=")
            if (eq !== -1) {
                data["var_" + tok.slice(0, eq).trim()] = tok.slice(eq + 1)
            } else if (tok === "*") {
                for (var k in formValues) {
                    data["field_" + k] = formValues[k]
                }
            } else if (formValues[tok] !== undefined) {
                data["field_" + tok] = formValues[tok]
            }
        }
        return data
    }

    Connections {
        target: backend
        function onPageLoaded(payload) {
            var copy = browserRoot.tabs.slice()
            var tab = Object.assign({}, copy[browserRoot.activeIdx])
            tab.address = payload.address || tab.address
            tab.title = payload.title || payload.destination_hash || "Page"
            tab.ast = payload.ast || []
            tab.raw = payload.raw_micron || ""
            tab.meta = payload.from_cache
                ? (payload.stale ? "LOADED FROM STALE CACHE" : "LOADED FROM LOCAL CACHE")
                : "FETCHED LIVE OVER RETICULUM"
            copy[browserRoot.activeIdx] = tab
            browserRoot.tabs = copy

            autoRefreshTimer.stop()
            browserRoot.pendingRefreshTarget = ""
            var astList = tab.ast || []
            for (var i = 0; i < astList.length; i++) {
                if (astList[i].type === "refresh" && astList[i].target) {
                    browserRoot.pendingRefreshTarget = astList[i].target
                    autoRefreshTimer.interval = Math.max(500, Math.round((astList[i].interval || 5) * 1000))
                    autoRefreshTimer.start()
                    break
                }
            }
        }
        function onPageError(err) {
            var copy = browserRoot.tabs.slice()
            var tab = Object.assign({}, copy[browserRoot.activeIdx])
            tab.meta = "ERROR: " + err
            copy[browserRoot.activeIdx] = tab
            browserRoot.tabs = copy

            autoRefreshTimer.stop()
            browserRoot.pendingRefreshTarget = ""
            var astList = tab.ast || []
            for (var i = 0; i < astList.length; i++) {
                if (astList[i].type === "refresh" && astList[i].target) {
                    browserRoot.pendingRefreshTarget = astList[i].target
                    autoRefreshTimer.interval = Math.max(500, Math.round((astList[i].interval || 5) * 1000))
                    autoRefreshTimer.start()
                    break
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0

        // Tabs Bar
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 8
            spacing: 6

            Repeater {
                model: browserRoot.tabs
                delegate: Rectangle {
                    height: 28
                    implicitWidth: Math.min(200, tabLbl.implicitWidth + 36)
                    color: index === browserRoot.activeIdx ? theme.border : theme.surfaceAlt
                    border.color: theme.border
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 4
                        spacing: 4
                        Text {
                            id: tabLbl
                            Layout.fillWidth: true
                            text: modelData.title || "New Tab"
                            elide: Text.ElideRight
                            color: index === browserRoot.activeIdx ? theme.surface : theme.text
                            font.pixelSize: 11
                        }
                        Text {
                            text: "×"
                            color: index === browserRoot.activeIdx ? theme.surface : theme.textMuted
                            font.pixelSize: 13
                            MouseArea {
                                anchors.fill: parent
                                onClicked: {
                                    if (browserRoot.tabs.length === 1) {
                                        browserRoot.tabs = [{ title: "New Tab", address: "", ast: [], raw: "", meta: "", showRaw: false, stack: [], stackIdx: -1 }]
                                        browserRoot.activeIdx = 0
                                    } else {
                                        var copy = browserRoot.tabs.slice()
                                        copy.splice(index, 1)
                                        browserRoot.tabs = copy
                                        if (browserRoot.activeIdx >= copy.length) {
                                            browserRoot.activeIdx = copy.length - 1
                                        }
                                    }
                                }
                            }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        anchors.rightMargin: 18
                        onClicked: browserRoot.activeIdx = index
                    }
                }
            }

            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "+ TAB"
                onClicked: {
                    browserRoot.tabs = browserRoot.tabs.concat([{ title: "New Tab", address: "", ast: [], raw: "", meta: "", showRaw: false, stack: [], stackIdx: -1 }])
                    browserRoot.activeIdx = browserRoot.tabs.length - 1
                }
            }
            Item { Layout.fillWidth: true }
        }

        // Toolbar
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 8
            Layout.rightMargin: 8
            spacing: 6

            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "←"
                enabled: browserRoot.activeTab().stackIdx > 0
                onClicked: {
                    var copy = browserRoot.tabs.slice()
                    var tab = Object.assign({}, copy[browserRoot.activeIdx])
                    tab.stackIdx -= 1
                    copy[browserRoot.activeIdx] = tab
                    browserRoot.tabs = copy
                    var entry = tab.stack[tab.stackIdx]
                    browserRoot.navigateActive(entry.address, false, entry.formData, false)
                }
            }
            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "→"
                enabled: browserRoot.activeTab().stackIdx >= 0 && browserRoot.activeTab().stackIdx < browserRoot.activeTab().stack.length - 1
                onClicked: {
                    var copy = browserRoot.tabs.slice()
                    var tab = Object.assign({}, copy[browserRoot.activeIdx])
                    tab.stackIdx += 1
                    copy[browserRoot.activeIdx] = tab
                    browserRoot.tabs = copy
                    var entry = tab.stack[tab.stackIdx]
                    browserRoot.navigateActive(entry.address, false, entry.formData, false)
                }
            }
            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "REFRESH"
                onClicked: {
                    var tab = browserRoot.activeTab()
                    var entry = tab.stack[tab.stackIdx] || ({})
                    browserRoot.navigateActive(tab.address, false, entry.formData || null, true)
                }
            }

            RetroTextField {
                id: addrField
                theme: browserRoot.theme
                Layout.fillWidth: true
                text: browserRoot.activeTab().address
                placeholderText: "Enter destination hash or hash:/page/index.mu"
                onAccepted: browserRoot.navigateActive(text, true, null, true)
            }

            RetroButton {
                theme: browserRoot.theme
                variant: "primary"
                compact: true
                text: "GO"
                onClicked: browserRoot.navigateActive(addrField.text, true, null, true)
            }

            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "☆ BOOKMARK"
                onClicked: {
                    var tab = browserRoot.activeTab()
                    if (!tab.address) return
                    var entry = tab.stack[tab.stackIdx] || ({})
                    backend.addBookmark(tab.title || tab.address, tab.address, entry.formData || ({}))
                }
            }

            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: "PIN OFFLINE"
                onClicked: {
                    var tab = browserRoot.activeTab()
                    if (!tab.address) return
                    backend.pinSite(tab.title || tab.address, tab.address)
                }
            }

            RetroButton {
                theme: browserRoot.theme
                compact: true
                text: browserRoot.activeTab().showRaw ? "RENDERED" : "RAW .MU"
                onClicked: {
                    var copy = browserRoot.tabs.slice()
                    var tab = Object.assign({}, copy[browserRoot.activeIdx])
                    tab.showRaw = !tab.showRaw
                    copy[browserRoot.activeIdx] = tab
                    browserRoot.tabs = copy
                }
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.topMargin: 4
            visible: browserRoot.activeTab().meta !== ""
            text: browserRoot.activeTab().meta
            color: theme.textMuted
            font.family: theme.monoFont
            font.pixelSize: 10
        }

        // Workspace: Left Rail (Live Nodes + Bookmarks) + Page Viewport
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 8
            spacing: 10

            // Left Rail
            Rectangle {
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                color: theme.surfaceAlt
                border.color: theme.border
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 6

                    Text {
                        text: "■ LIVE NODES"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }

                    RetroTextField {
                        theme: browserRoot.theme
                        mutedBorder: true
                        Layout.fillWidth: true
                        placeholderText: "Filter nodes..."
                        font.pixelSize: 11
                        onTextChanged: backend.railNodesModel.filterText = text
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.railNodesModel
                        delegate: RowLayout {
                            width: ListView.view.width
                            height: 26
                            spacing: 4
                            RetroButton {
                                theme: browserRoot.theme
                                variant: "ghost"
                                compact: true
                                Layout.fillWidth: true
                                text: displayName || destinationHash.slice(0, 12)
                                onClicked: browserRoot.openAddress(destinationHash + ":/page/index.mu", false, null)
                            }
                            Text {
                                text: hops + "h"
                                color: theme.textMuted
                                font.family: theme.monoFont
                                font.pixelSize: 10
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderMuted }

                    Text {
                        text: "■ BOOKMARKS"
                        color: theme.textMuted
                        font.family: theme.monoFont
                        font.pixelSize: 11
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 130
                        clip: true
                        model: backend.bookmarks
                        delegate: RowLayout {
                            width: ListView.view.width
                            height: 26
                            RetroButton {
                                theme: browserRoot.theme
                                variant: "ghost"
                                compact: true
                                Layout.fillWidth: true
                                text: modelData.title || modelData.address
                                onClicked: browserRoot.openAddress(modelData.address, false, modelData.data || null)
                            }
                            RetroButton {
                                theme: browserRoot.theme
                                variant: "ghost"
                                compact: true
                                text: "×"
                                onClicked: backend.deleteBookmark(modelData.id)
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderMuted }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            Layout.fillWidth: true
                            text: "■ PINNED (OFFLINE)"
                            color: theme.textMuted
                            font.family: theme.monoFont
                            font.pixelSize: 11
                            font.bold: true
                        }
                        RetroButton {
                            theme: browserRoot.theme
                            compact: true
                            text: "SYNC"
                            onClicked: backend.syncPinnedSites()
                        }
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 130
                        clip: true
                        model: backend.pinnedSites
                        delegate: RowLayout {
                            width: ListView.view.width
                            height: 26
                            RetroButton {
                                theme: browserRoot.theme
                                variant: "ghost"
                                compact: true
                                Layout.fillWidth: true
                                text: (modelData.last_status === "synced" ? "● " : "○ ") + (modelData.title || modelData.address)
                                onClicked: browserRoot.openAddress(modelData.address, false, null)
                            }
                            RetroButton {
                                theme: browserRoot.theme
                                variant: "ghost"
                                compact: true
                                text: "×"
                                onClicked: backend.unpinSite(modelData.id)
                            }
                        }
                    }
                }
            }

            // Dark terminal canvas? Nope, we adapt foregrounds dynamically so YoRHa doesn't turn into a void.
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: theme.surface
                border.color: theme.border
                border.width: 1

                Flickable {
                    anchors.fill: parent
                    anchors.margins: 16
                    contentWidth: width
                    contentHeight: docCol.implicitHeight
                    clip: true

                    Column {
                        id: docCol
                        width: parent.width
                        spacing: 0

                        TextEdit {
                            visible: browserRoot.activeTab().showRaw
                            width: parent.width
                            readOnly: true
                            selectByMouse: true
                            wrapMode: TextEdit.Wrap
                            text: browserRoot.activeTab().raw
                            color: theme.text
                            font.family: theme.monoFont
                            font.pixelSize: 12
                        }

                        Repeater {
                            model: browserRoot.activeTab().showRaw ? [] : browserRoot.buildRenderBlocks(browserRoot.activeTab().ast)
                            delegate: Loader {
                                width: docCol.width
                                property var block: modelData
                                sourceComponent: {
                                    if (block.type === "rich") return richComp
                                    return lineComp
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: richComp
        TextEdit {
            id: richEdit
            readOnly: true
            selectByMouse: true
            activeFocusOnPress: true
            textFormat: TextEdit.RichText
            wrapMode: TextEdit.Wrap
            text: block.html || ""
            color: theme.text
            selectionColor: theme.accent
            selectedTextColor: "#ffffff"
            font.family: theme.monoFont
            font.pixelSize: 13
            onLinkActivated: function(href) { browserRoot.handleLinkClick(href) }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.RightButton
                onClicked: browserContextMenu.popup()
            }

            RetroMenu {
                id: browserContextMenu
                theme: browserRoot.theme
                RetroMenuItem {
                    theme: browserRoot.theme
                    text: "Copy"
                    enabled: richEdit.selectedText.length > 0
                    onTriggered: richEdit.copy()
                }
                RetroMenuItem {
                    theme: browserRoot.theme
                    text: "Select All"
                    onTriggered: richEdit.selectAll()
                }
                MenuSeparator {}
                RetroMenuItem {
                    theme: browserRoot.theme
                    text: "Refresh"
                    onTriggered: {
                        var tab = browserRoot.activeTab()
                        var entry = tab.stack[tab.stackIdx] || ({})
                        browserRoot.navigateActive(tab.address, false, entry.formData || null, true)
                    }
                }
                RetroMenuItem {
                    theme: browserRoot.theme
                    text: "Toggle Raw .mu"
                    onTriggered: {
                        var copy = browserRoot.tabs.slice()
                        var tab = Object.assign({}, copy[browserRoot.activeIdx])
                        tab.showRaw = !tab.showRaw
                        copy[browserRoot.activeIdx] = tab
                        browserRoot.tabs = copy
                    }
                }
            }
        }
    }

    Component {
        id: emptyComp
        Item { height: 0; visible: false }
    }

    Component {
        id: hrComp
        Rectangle { height: 1; color: theme.borderMuted }
    }

    Component {
        id: spacerComp
        Item { height: 10 }
    }

    Component {
        id: preComp
        Rectangle {
            color: theme.surfaceAlt
            border.color: theme.border
            border.width: 1
            implicitHeight: preTxt.implicitHeight + 16
            TextEdit {
                id: preTxt
                anchors.fill: parent
                anchors.margins: 8
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                text: block.text || ""
                color: theme.text
                font.family: theme.monoFont
                font.pixelSize: 12
            }
        }
    }

    Component {
        id: headingComp
        Flow {
            spacing: 0
            topPadding: 6
            bottomPadding: 4
            Repeater {
                model: block.runs || []
                delegate: Text {
                    text: modelData.kind === "link" ? modelData.label : (modelData.text || "")
                    color: modelData.kind === "link" ? theme.accent : theme.safeFg(modelData.fg, modelData.bg)
                    font.family: theme.monoFont
                    font.bold: true
                    font.pixelSize: block.level === 1 ? 18 : (block.level === 2 ? 15 : 13)
                }
            }
        }
    }

    Component {
        id: lineComp
        Flow {
            spacing: 0
            leftPadding: (block.indent || 0) * 14
            Repeater {
                model: block.runs || []
                delegate: Loader {
                    property var run: modelData
                    sourceComponent: {
                        if (run.kind === "link") return linkRunComp
                        if (run.kind === "field") return fieldRunComp
                        return textRunComp
                    }
                }
            }
        }
    }

    Component {
        id: textRunComp
        Rectangle {
            color: run.bg ? run.bg : "transparent"
            implicitWidth: runTxt.implicitWidth
            implicitHeight: runTxt.implicitHeight
            TextEdit {
                id: runTxt
                readOnly: true
                selectByMouse: true
                activeFocusOnPress: true
                padding: 0
                text: run.text || ""
                color: theme.safeFg(run.fg, run.bg)
                font.family: theme.monoFont
                font.pixelSize: 13
                font.bold: !!run.bold
                font.italic: !!run.italic
                font.underline: !!run.underline
                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.RightButton
                    onClicked: runMenu.popup()
                }
                RetroMenu {
                    id: runMenu
                    theme: browserRoot.theme
                    RetroMenuItem {
                        theme: browserRoot.theme
                        text: "Copy"
                        onTriggered: {
                            if (runTxt.selectedText.length > 0) runTxt.copy()
                            else backend.copyToClipboard(runTxt.text)
                        }
                    }
                }
            }
        }
    }

    Component {
        id: linkRunComp
        Text {
            text: run.label || run.target || ""
            color: theme.accent
            font.family: theme.monoFont
            font.pixelSize: 13
            font.underline: true
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (run.external) {
                        backend.openExternalUrl(run.target)
                    } else if (run.is_file) {
                        browserRoot.queueFile(run.target)
                    } else {
                        var fd = run.fields ? browserRoot.collectFields(run.fields) : null
                        browserRoot.navigateActive(run.target, true, fd, !!fd)
                    }
                }
            }
        }
    }

    Component {
        id: fieldRunComp
        Item {
            implicitWidth: fieldLoader.implicitWidth
            implicitHeight: fieldLoader.implicitHeight
            Loader {
                id: fieldLoader
                property var fieldData: run
                sourceComponent: run.field_type === "checkbox" ? checkFieldComp : textFieldComp
            }
        }
    }

    Component {
        id: textFieldComp
        RetroTextField {
            theme: browserRoot.theme
            implicitWidth: 180
            text: fieldData.value || ""
            echoMode: fieldData.field_type === "password" ? TextInput.Password : TextInput.Normal
            Component.onCompleted: browserRoot.formValues[fieldData.name] = text
            onTextChanged: browserRoot.formValues[fieldData.name] = text
        }
    }

    Component {
        id: checkFieldComp
        RetroCheckBox {
            theme: browserRoot.theme
            text: fieldData.label || fieldData.name || ""
            checked: !!fieldData.checked
            Component.onCompleted: {
                if (checked) browserRoot.formValues[fieldData.name] = fieldData.value || "on"
            }
            onCheckedChanged: {
                if (checked) browserRoot.formValues[fieldData.name] = fieldData.value || "on"
                else delete browserRoot.formValues[fieldData.name]
            }
        }
    }
}
