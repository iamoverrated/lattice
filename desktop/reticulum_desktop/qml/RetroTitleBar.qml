import QtQuick
import QtQuick.Layouts

Rectangle {
    id: bar
    required property var theme
    property string title: ""
    property int barHeight: 28
    default property alias actions: actionsRow.data

    color: theme.titleBg
    implicitHeight: barHeight
    height: barHeight

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 8
        spacing: 10

        Text {
            text: bar.title
            color: bar.theme.titleText
            font.family: bar.theme.monoFont
            font.pixelSize: 11
            font.bold: true
            font.letterSpacing: 0.9
        }

        Column {
            Layout.fillWidth: true
            spacing: 2
            opacity: 0.35
            Repeater {
                model: 3
                Rectangle {
                    width: parent.width
                    height: 1
                    color: bar.theme.titleText
                }
            }
        }

        RowLayout {
            id: actionsRow
            spacing: 6
        }
    }
}
