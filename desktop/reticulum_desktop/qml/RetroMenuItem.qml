import QtQuick
import QtQuick.Controls

MenuItem {
    id: item
    required property var theme

    implicitWidth: Math.max(160, contentItem.implicitWidth + 24)
    implicitHeight: 28

    background: Rectangle {
        color: item.highlighted && item.enabled ? item.theme.accent : "transparent"
    }

    contentItem: Text {
        text: item.text
        font.family: item.theme.monoFont
        font.pixelSize: 11
        color: item.highlighted && item.enabled
            ? "#ffffff"
            : (item.enabled ? item.theme.text : item.theme.textMuted)
        verticalAlignment: Text.AlignVCenter
        leftPadding: 10
        rightPadding: 10
    }
}
