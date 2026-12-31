import QtQuick
import QtQuick.Controls

ProgressBar {
    id: bar
    required property var theme

    implicitWidth: 180
    implicitHeight: 14

    background: Rectangle {
        implicitWidth: 180
        implicitHeight: 14
        radius: 0
        color: bar.theme.surfaceAlt
        border.color: bar.theme.border
        border.width: 1
    }

    contentItem: Item {
        implicitWidth: 176
        implicitHeight: 10

        Rectangle {
            width: bar.visualPosition * parent.width
            height: parent.height
            radius: 0
            color: bar.visualPosition >= 1.0 ? bar.theme.ok : bar.theme.accent
        }
    }
}
