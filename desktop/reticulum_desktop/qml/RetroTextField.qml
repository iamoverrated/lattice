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
}
