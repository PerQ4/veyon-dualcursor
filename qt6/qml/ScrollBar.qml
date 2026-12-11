// Copyright (C) 2017 The Qt Company Ltd.
// SPDX-License-Identifier: LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only
// Qt-Security score:significant reason:default

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Templates as T
import "."
import "Theme.js" as Theme

T.ScrollBar {
    id: control

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitContentHeight + topPadding + bottomPadding)

    padding: 2
    visible: control.policy !== T.ScrollBar.AlwaysOff
    minimumSize: orientation === Qt.Horizontal ? height / width : width / height

    contentItem: Rectangle {
        implicitWidth: 10
        implicitHeight: 10
        radius: 3
        color: pressed ? Theme.accent : "#A8C4E8"
        border.width: 1
        border.color: pressed ? "#1E4F9C" : "#7A96B5"
        opacity: 1.0
    }

    background: Rectangle {
        implicitWidth: 12
        implicitHeight: 12
        color: Theme.surfaceAlt
        border.width: 1
        border.color: Theme.border
    }
}
