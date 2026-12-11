from PySide6.QtGui import QColor, QPalette


def xp_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#ECE9D8"))
    palette.setColor(QPalette.WindowText, QColor("#1A1A1A"))
    palette.setColor(QPalette.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.AlternateBase, QColor("#F5F3EA"))
    palette.setColor(QPalette.Light, QColor("#FFFFFF"))
    palette.setColor(QPalette.Midlight, QColor("#F5F3EA"))
    palette.setColor(QPalette.Mid, QColor("#ACA899"))
    palette.setColor(QPalette.Dark, QColor("#003C74"))
    palette.setColor(QPalette.Shadow, QColor("#ACA899"))
    palette.setColor(QPalette.Text, QColor("#1A1A1A"))
    palette.setColor(QPalette.Button, QColor("#ECE9D8"))
    palette.setColor(QPalette.ButtonText, QColor("#1A1A1A"))
    palette.setColor(QPalette.BrightText, QColor("#FFFFFF"))
    palette.setColor(QPalette.Highlight, QColor("#316AC5"))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ToolTipBase, QColor("#FFFFE1"))
    palette.setColor(QPalette.ToolTipText, QColor("#1A1A1A"))
    if hasattr(QPalette, "PlaceholderText"):
        palette.setColor(QPalette.PlaceholderText, QColor("#8A8A8A"))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#8A8A8A"))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#8A8A8A"))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#8A8A8A"))
    return palette
