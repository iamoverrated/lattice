import QtQuick
import QtQuick.Controls

Menu {
    id: menu
    required property var theme

    padding: 3

    background: Rectangle {
        implicitWidth: 180
        color: menu.theme.surface
        border.color: menu.theme.border
        border.width: 1
    }
}
