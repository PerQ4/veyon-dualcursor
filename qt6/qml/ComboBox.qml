// Copyright (C) 2017 The Qt Company Ltd.
// SPDX-License-Identifier: LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only
// Qt-Security score:significant reason:default

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Controls.Basic.impl
import "Theme.js" as Theme
import QtQuick.Templates as T
import "."

T.ComboBox {
    id: control

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding,
                             implicitIndicatorHeight + topPadding + bottomPadding)

    leftPadding: padding + (!control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width + spacing)
    rightPadding: padding + (control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width + spacing)

    delegate: ItemDelegate {
        id: item
        required property var model
        required property int index

        width: ListView.view.width
        height: 30
        padding: 0
        text: model[control.textRole]
        font.family: Theme.font
        font.pixelSize: Theme.fontSize
        font.weight: control.currentIndex === index ? Font.DemiBold : Font.Normal
        highlighted: control.highlightedIndex === index
        hoverEnabled: true

        contentItem: Text {
            leftPadding: 10
            rightPadding: 10
            text: item.text
            font: item.font
            color: item.highlighted ? Theme.highlightText : Theme.text
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: 2
            color: item.highlighted
                   ? Theme.highlight
                   : (item.hovered ? Theme.accentSoft : "transparent")
        }
    }

    indicator: Rectangle {
        x: control.mirrored ? control.padding : control.width - width - control.padding
        y: control.topPadding + (control.availableHeight - height) / 2
        width: 18
        height: Math.max(18, control.availableHeight - 4)
        radius: 2
        color: Theme.face
        border.width: 1
        border.color: Theme.border
        Text {
            anchors.centerIn: parent
            text: "▼"
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: 10
        }
    }

    contentItem: T.TextField {
        implicitHeight: contentHeight + topPadding + bottomPadding
        leftPadding: !control.mirrored ? 12 : control.editable && activeFocus ? 3 : 1
        rightPadding: control.mirrored ? 12 : control.editable && activeFocus ? 3 : 1
        topPadding: 6 - control.padding
        bottomPadding: 6 - control.padding

        text: control.editable ? control.editText : control.displayText

        enabled: control.editable
        autoScroll: control.editable
        readOnly: control.down
        inputMethodHints: control.inputMethodHints
        validator: control.validator
        selectByMouse: control.selectTextByMouse

        color: control.enabled ? Theme.text : Theme.disabled
        font.family: Theme.font
        font.pixelSize: Theme.fontSize
        selectionColor: Theme.highlight
        selectedTextColor: Theme.highlightText
        verticalAlignment: Text.AlignVCenter

        ContextMenu.menu: TextEditingContextMenu {
            editor: parent
        }

        background: Rectangle {
            visible: control.enabled && control.editable && !control.flat
            border.width: parent && parent.activeFocus ? 2 : 1
            border.color: parent && parent.activeFocus ? control.palette.highlight :
                          Qt.styleHints.accessibility.contrastPreference === Qt.HighContrast ?
                          control.palette.buttonText : control.palette.button
            color: control.palette.base
        }
    }

    background: Rectangle {
        implicitWidth: 140
        implicitHeight: 28
        radius: 2
        color: Theme.face
        border.width: 1
        border.color: control.visualFocus ? Theme.title : Theme.border
    }

    popup: T.Popup {
        y: control.height + 2
        width: control.width
        height: Math.min(contentItem.implicitHeight + topPadding + bottomPadding,
                         (control.Window ? control.Window.height : 600) - topMargin - bottomMargin)
        topMargin: 6
        bottomMargin: 6
        padding: 4
        font: control.font
        palette: control.palette

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            highlightMoveDuration: 0

            T.ScrollIndicator.vertical: ScrollIndicator { }
        }

        background: Rectangle {
            color: Theme.surface
            radius: 3
            border.width: 1
            border.color: Theme.border
        }
    }
}
