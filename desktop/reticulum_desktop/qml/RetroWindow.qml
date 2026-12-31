import QtQuick
import QtQuick.Layouts

Item {
    id: win
    required property var theme
    property string title: ""
    property int titleBarHeight: 26
    default property alias content: bodyCol.data
    property alias headerActions: titleBar.actions

    implicitWidth: mainCol.implicitWidth + 3
    implicitHeight: mainCol.implicitHeight + 3

    // Hard pixel-offset drop shadow matching site/styles.css .window
    Rectangle {
        anchors.fill: windowFrame
        anchors.leftMargin: 3
        anchors.topMargin: 3
        anchors.rightMargin: -3
        anchors.bottomMargin: -3
        color: win.theme.border
        opacity: 0.85
    }

    Rectangle {
        id: windowFrame
        anchors.fill: parent
        anchors.rightMargin: 3
        anchors.bottomMargin: 3
        color: win.theme.surface
        border.color: win.theme.border
        border.width: 1

        ColumnLayout {
            id: mainCol
            anchors.fill: parent
            spacing: 0

            RetroTitleBar {
                id: titleBar
                Layout.fillWidth: true
                theme: win.theme
                title: win.title
                barHeight: win.titleBarHeight
            }

            ColumnLayout {
                id: bodyCol
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0
            }
        }
    }
}
