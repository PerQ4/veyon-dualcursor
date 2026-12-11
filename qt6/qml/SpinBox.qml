// Copyright (C) 2017 The Qt Company Ltd.
// SPDX-License-Identifier: LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only
// Qt-Security score:significant reason:default

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Controls.Basic.impl
import QtQuick.Templates as T
import "."
import "Theme.js" as Theme

T.SpinBox {
    id: control

    // Note: the width of the indicators are calculated into the padding
    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            contentItem.implicitWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             up.implicitIndicatorHeight, down.implicitIndicatorHeight)

    leftPadding: padding + (control.mirrored ? (up.indicator ? up.indicator.width : 0) : (down.indicator ? down.indicator.width : 0))
    rightPadding: padding + (control.mirrored ? (down.indicator ? down.indicator.width : 0) : (up.indicator ? up.indicator.width : 0))

    validator: IntValidator {
        locale: control.locale.name
        bottom: Math.min(control.from, control.to)
        top: Math.max(control.from, control.to)
    }

    contentItem: TextInput {
        z: 2
        text: control.displayText
        clip: width < implicitWidth
        padding: 6

        font.family: Theme.font
        font.pixelSize: Theme.fontSize
        color: control.enabled ? Theme.text : Theme.disabled
        selectionColor: Theme.highlight
        selectedTextColor: Theme.highlightText
        horizontalAlignment: Qt.AlignHCenter
        verticalAlignment: Qt.AlignVCenter

        readOnly: !control.editable
        validator: control.validator
        inputMethodHints: control.inputMethodHints

        ContextMenu.menu: TextEditingContextMenu {
            editor: parent
        }

        Rectangle {
            width: parent.width
            height: parent.height
            visible: control.activeFocus
            color: "transparent"
            border.color: control.palette.highlight
            border.width: 2
        }
    }

    up.indicator: Rectangle {
        x: control.mirrored ? 0 : control.width - width
        height: control.height
        implicitWidth: 30
        implicitHeight: 28
        radius: 3
        border.width: 1
        border.color: control.up.pressed ? "#7A96B5" : "#9DB2CC"
        gradient: Gradient {
            GradientStop { position: 0.0; color: control.up.pressed ? "#DCE6F2" : "#FFFFFF" }
            GradientStop { position: 0.55; color: control.up.pressed ? "#CFDAE8" : "#F1F5FB" }
            GradientStop { position: 1.0; color: control.up.pressed ? "#C4D2E3" : "#DCE6F2" }
        }

        Rectangle {
            x: (parent.width - width) / 2
            y: (parent.height - height) / 2
            width: parent.width / 3
            height: 2
            color: enabled ? Theme.text : Theme.disabled
        }
        Rectangle {
            x: (parent.width - width) / 2
            y: (parent.height - height) / 2
            width: 2
            height: parent.width / 3
            color: enabled ? Theme.text : Theme.disabled
        }
    }

    down.indicator: Rectangle {
        x: control.mirrored ? control.width - width : 0
        height: control.height
        implicitWidth: 30
        implicitHeight: 28
        radius: 3
        border.width: 1
        border.color: control.down.pressed ? "#7A96B5" : "#9DB2CC"
        gradient: Gradient {
            GradientStop { position: 0.0; color: control.down.pressed ? "#DCE6F2" : "#FFFFFF" }
            GradientStop { position: 0.55; color: control.down.pressed ? "#CFDAE8" : "#F1F5FB" }
            GradientStop { position: 1.0; color: control.down.pressed ? "#C4D2E3" : "#DCE6F2" }
        }

        Rectangle {
            x: (parent.width - width) / 2
            y: (parent.height - height) / 2
            width: parent.width / 3
            height: 2
            color: enabled ? Theme.text : Theme.disabled
        }
    }

    background: Rectangle {
        implicitWidth: 140
        radius: 3
        color: Theme.field
        border.width: 1
        border.color: Theme.border
    }
}
