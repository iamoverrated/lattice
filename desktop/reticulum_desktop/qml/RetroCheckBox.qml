import QtQuick
import QtQuick.Controls

CheckBox {
    id: cb
    required property var theme

    font.family: theme.monoFont
    font.pixelSize: 12
    spacing: 8

    indicator: Rectangle {
        implicitWidth: 16
        implicitHeight: 16
        x: cb.leftPadding
        y: parent.height / 2 - height / 2
        radius: 0
        color: cb.theme.surfaceAlt
        border.color: cb.hovered ? cb.theme.accent : cb.theme.border
        border.width: 1

        Rectangle {
            width: 8
            height: 8
            anchors.centerIn: parent
            radius: 0
            color: cb.theme.accent
            visible: cb.checked
        }
    }

    contentItem: Text {
        text: cb.text
        font: cb.font
        color: cb.theme.text
        wrapMode: Text.WordWrap
        verticalAlignment: Text.AlignVCenter
        leftPadding: cb.indicator.width + cb.spacing
    }

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
}
