"""Locate visible Qt Quick controls, including repeater delegates and popups."""

import time

from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtTest import QTest


class UI:
    def __init__(self, window):
        self.window = window

    def obj(self, name):
        child = self.window.findChild(QObject, name)
        if child is not None:
            return child

        def find(item):
            if item.objectName() == name:
                return item
            for sub in item.childItems():
                result = find(sub)
                if result is not None:
                    return result
            return None

        item = find(self.window.contentItem())
        assert item is not None, name
        return item

    def press(self, name):
        item = self.obj(name)
        assert item.isVisible() and item.isEnabled(), name
        pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        assert 0 < pos.x() < self.window.width() and 0 < pos.y() < self.window.height(), (
            name,
            pos,
        )
        QTest.mouseMove(self.window, pos.toPoint())
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, pos.toPoint())
        QTest.qWait(140)
        time.sleep(0.005)

    def number(self, name, value):
        self.press(name + "Input")
        QTest.keyClick(self.window, Qt.Key_A, Qt.ControlModifier)
        for digit in str(value):
            QTest.keyClick(
                self.window, Qt.Key_Minus if digit == "-" else getattr(Qt, "Key_" + digit)
            )
        QTest.keyClick(self.window, Qt.Key_Return)
        QTest.qWait(130)
