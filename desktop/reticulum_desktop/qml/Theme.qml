import QtQuick

QtObject {
    id: theme
    property string name: backend ? backend.themeName : "yorha"

    readonly property var palettes: ({
        "yorha": {
            bg: "#cfc9b0",
            surface: "#dcd7c2",
            surfaceAlt: "#d2ccb4",
            border: "#38342c",
            borderMuted: "#7d7767",
            text: "#221f19",
            textMuted: "#4d483c",
            accent: "#a83828",
            ok: "#2d5e3f",
            warn: "#8a5a10",
            err: "#a82e22",
            titleBg: "#38342c",
            titleText: "#dcd7c2",
            viewportBg: "#1b1915",
            viewportText: "#e2dcc4"
        },
        "bunker": {
            bg: "#181713",
            surface: "#211f1a",
            surfaceAlt: "#292620",
            border: "#8a836d",
            borderMuted: "#555043",
            text: "#e2dcc4",
            textMuted: "#a8a088",
            accent: "#e07f4d",
            ok: "#7fb883",
            warn: "#e0b05c",
            err: "#e06c60",
            titleBg: "#2e2b24",
            titleText: "#e2dcc4",
            viewportBg: "#161511",
            viewportText: "#e2dcc4"
        },
        "platinum": {
            bg: "#c6c7c4",
            surface: "#e4e4e0",
            surfaceAlt: "#d5d5d0",
            border: "#2c2d30",
            borderMuted: "#8c8e94",
            text: "#141517",
            textMuted: "#47494e",
            accent: "#1f4380",
            ok: "#1d6f42",
            warn: "#9c6500",
            err: "#a82424",
            titleBg: "#d0d0cb",
            titleText: "#141517",
            viewportBg: "#1c1e22",
            viewportText: "#e2e6ee"
        },
        "graphite": {
            bg: "#181a1e",
            surface: "#21242a",
            surfaceAlt: "#2a2e36",
            border: "#6d7584",
            borderMuted: "#474c56",
            text: "#e4e8f0",
            textMuted: "#9ea7b8",
            accent: "#6b9eff",
            ok: "#5ec28b",
            warn: "#e5b555",
            err: "#e87272",
            titleBg: "#2e333c",
            titleText: "#e4e8f0",
            viewportBg: "#14161a",
            viewportText: "#e4e8f0"
        }
    })

    readonly property var current: palettes[name] || palettes["yorha"]
    readonly property color bg: current.bg
    readonly property color surface: current.surface
    readonly property color surfaceAlt: current.surfaceAlt
    readonly property color border: current.border
    readonly property color borderMuted: current.borderMuted
    readonly property color text: current.text
    readonly property color textMuted: current.textMuted
    readonly property color accent: current.accent
    readonly property color ok: current.ok
    readonly property color warn: current.warn
    readonly property color err: current.err
    readonly property color titleBg: current.titleBg
    readonly property color titleText: current.titleText
    readonly property color viewportBg: surface
    readonly property color viewportText: text
    readonly property string monoFont: Qt.platform.os === "windows" ? "Consolas" : "monospace"

    function _lum(hex) {
        var s = String(hex || "")
        if (s.length !== 7 || s[0] !== "#") return -1
        var r = parseInt(s.slice(1, 3), 16) / 255.0
        var g = parseInt(s.slice(3, 5), 16) / 255.0
        var b = parseInt(s.slice(5, 7), 16) / 255.0
        return 0.299 * r + 0.587 * g + 0.114 * b
    }

    function safeFg(fgColor, bgColor) {
        var bg = bgColor || surface
        var bgL = _lum(bg)
        if (!fgColor) {
            if (bgColor && bgL >= 0) return bgL > 0.5 ? "#1b1915" : "#e6e2d0"
            return text
        }
        var fgL = _lum(fgColor)
        if (fgL < 0 || bgL < 0) return fgColor
        if (bgL > 0.5 && fgL > 0.55) return "#221f19"
        if (bgL <= 0.5 && fgL < 0.35) return "#e6e2d0"
        return fgColor
    }

    function nextTheme() {
        var order = ["yorha", "bunker", "platinum", "graphite"]
        var idx = order.indexOf(name)
        backend.themeName = order[(idx + 1) % order.length]
    }
}
