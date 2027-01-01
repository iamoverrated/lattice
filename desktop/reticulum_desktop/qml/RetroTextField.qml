import QtQuick
import QtQuick.Controls

TextField {
    id: field
    required property var theme
    property bool mutedBorder: false

    font.family: theme.monoFont
    font.pixelSize: 12
    color: theme.text
    placeholderTextColor: theme.textMuted
    selectionColor: theme.accent
    selectedTextColor: "#ffffff"
    selectByMouse: true

    leftPadding: 8
    rightPadding: 8
    topPadding: 6
    bottomPadding: 6

    background: Rectangle {
        radius: 0
        color: field.theme.surfaceAlt
        border.color: field.activeFocus ? field.theme.accent : (field.mutedBorder ? field.theme.borderMuted : field.theme.border)
        border.width: 1
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.RightButton
        cursorShape: Qt.IBeamCursor
        onClicked: {
            field.forceActiveFocus()
            tfMenu.popup()
        }
    }

    RetroMenu {
        id: tfMenu
        theme: field.theme
        RetroMenuItem {
            theme: field.theme
            text: "Cut"
            enabled: !field.readOnly && field.selectedText.length > 0
            onTriggered: field.cut()
        }
        RetroMenuItem {
            theme: field.theme
            text: "Copy"
            enabled: field.selectedText.length > 0
            onTriggered: field.copy()
        }
        RetroMenuItem {
            theme: field.theme
            text: "Paste"
            enabled: !field.readOnly && field.canPaste
            onTriggered: field.paste()
        }
        MenuSeparator {}
        RetroMenuItem {
            theme: field.theme
            text: "Select All"
            enabled: field.text.length > 0
            onTriggered: field.selectAll()
        }
    }
}
