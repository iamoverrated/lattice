import QtQuick
import QtQuick.Controls

Button {
    id: btn
    property var theme
    property string variant: "default" // "default" | "primary" | "titlebar" | "tab" | "danger" | "ghost"
    property bool active: false
    property bool compact: false
    property int textAlignment: variant === "ghost" ? Text.AlignLeft : Text.AlignHCenter

    hoverEnabled: true
    opacity: enabled ? 1.0 : 0.45

    font.family: theme.monoFont
    font.pixelSize: compact ? 10 : 11
    font.bold: variant !== "ghost"
    font.letterSpacing: variant === "ghost" ? 0.0 : 0.5

    leftPadding: variant === "titlebar" ? 8 : (compact ? 8 : 12)
    rightPadding: variant === "titlebar" ? 8 : (compact ? 8 : 12)
    topPadding: variant === "titlebar" ? 3 : (compact ? 4 : 6)
    bottomPadding: variant === "titlebar" ? 3 : (compact ? 4 : 6)

    readonly property bool isHot: hovered || down

    background: Rectangle {
        radius: 0
        border.width: btn.variant === "ghost" && !btn.isHot && !btn.active ? 0 : 1
        border.color: {
            if (btn.variant === "primary") return btn.isHot ? btn.theme.border : btn.theme.accent
            if (btn.variant === "titlebar") return btn.theme.titleText
            if (btn.variant === "danger") return btn.theme.err
            if (btn.variant === "ghost") return btn.isHot || btn.active ? btn.theme.borderMuted : "transparent"
            return btn.theme.border
        }
        color: {
            if (btn.variant === "primary") return btn.isHot ? btn.theme.border : btn.theme.accent
            if (btn.variant === "titlebar") return btn.isHot ? btn.theme.surface : "transparent"
            if (btn.variant === "danger") return btn.isHot ? btn.theme.err : btn.theme.surfaceAlt
            if (btn.variant === "tab") return (btn.active || btn.isHot) ? btn.theme.border : btn.theme.surfaceAlt
            if (btn.variant === "ghost") return (btn.active || btn.isHot) ? btn.theme.surface : "transparent"
            return btn.isHot ? btn.theme.border : btn.theme.surfaceAlt
        }
    }

    contentItem: Text {
        text: btn.text
        font: btn.font
        elide: btn.variant === "ghost" ? Text.ElideRight : Text.ElideNone
        horizontalAlignment: btn.textAlignment
        verticalAlignment: Text.AlignVCenter
        color: {
            if (btn.variant === "primary") return "#ffffff"
            if (btn.variant === "titlebar") return btn.isHot ? btn.theme.text : btn.theme.titleText
            if (btn.variant === "danger") return btn.isHot ? "#ffffff" : btn.theme.err
            if (btn.variant === "tab") return (btn.active || btn.isHot) ? btn.theme.surface : btn.theme.text
            if (btn.variant === "ghost") return btn.theme.text
            return btn.isHot ? btn.theme.surface : btn.theme.text
        }
    }

    HoverHandler {
        cursorShape: btn.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    }
}
