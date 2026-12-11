import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T
import QtQuick.Controls.impl
import "Theme.js" as Theme
import "."

T.Dialog {
    id: control

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitContentWidth + leftPadding + rightPadding,
                            implicitHeaderWidth,
                            implicitFooterWidth)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding
                             + (implicitHeaderHeight > 0 ? implicitHeaderHeight + spacing : 0)
                             + (implicitFooterHeight > 0 ? implicitFooterHeight + spacing : 0))

    padding: 10
    font.family: Theme.font
    font.pixelSize: Theme.fontSize

    background: Rectangle {
        color: Theme.face
        border.width: 1
        border.color: Theme.dark
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#FFFFFF" }
            GradientStop { position: 0.35; color: Theme.face }
            GradientStop { position: 1.0; color: "#D6D2C2" }
        }
    }

    header: Rectangle {
        visible: control.title !== ""
        height: visible ? 28 : 0
        color: Theme.title
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0058EE" }
            GradientStop { position: 0.55; color: "#2E6BC4" }
            GradientStop { position: 1.0; color: "#3A6EA5" }
        }
        Label {
            anchors.fill: parent
            anchors.leftMargin: 6
            anchors.rightMargin: 6
            text: control.title
            color: Theme.titleText
            font.family: Theme.font
            font.pixelSize: Theme.fontSize
            font.bold: true
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    footer: DialogButtonBox {
        visible: count > 0
        background: Rectangle { color: Theme.face }
    }

    T.Overlay.modal: Rectangle {
        color: "#55316AC5"
    }

    T.Overlay.modeless: Rectangle {
        color: "#22000000"
    }
}
