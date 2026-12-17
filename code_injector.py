import os
import logging

# Note: Do NOT disable web security (--disable-web-security) globally.
# Local assets are served via the isolated 127.0.0.1 sandbox HTTP server (core.sandbox_server).

from PyQt6.QtWidgets import QTextEdit, QPlainTextEdit, QWidget
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtCore import Qt, QSize, QRect, QUrl
from PyQt6.QtGui import QColor, QFont, QTextFormat, QPainter

from core.sandbox_server import ensure_sandbox_server

logger = logging.getLogger(__name__)

def get_local_base_url():
    workspace_dir = os.path.dirname(os.path.abspath(__file__))
    return QUrl(ensure_sandbox_server(workspace_dir))


class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.codeEditor = editor

    def sizeHint(self):
        return QSize(self.codeEditor.lineNumberAreaWidth(), 0)

    def paintEvent(self, event):
        self.codeEditor.lineNumberAreaPaintEvent(event)

class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineNumberArea = LineNumberArea(self)

        self.blockCountChanged.connect(self.updateLineNumberAreaWidth)
        self.updateRequest.connect(self.updateLineNumberArea)
        self.cursorPositionChanged.connect(self.highlightCurrentLine)

        self.updateLineNumberAreaWidth(0)
        self.highlightCurrentLine()

        self.setStyleSheet("""
            QPlainTextEdit {
                background-color: #18181b;
                color: #f4f4f5;
                border: 1px solid #27272a;
                border-radius: 6px;
                font-family: 'Menlo', 'Monaco', 'JetBrains Mono', 'Courier New', monospace;
                font-size: 12px;
            }
        """)

        font = QFont("Courier New", 11)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(' ') * 4)

    def lineNumberAreaWidth(self):
        digits = 1
        max_blocks = max(1, self.blockCount())
        while max_blocks >= 10:
            max_blocks //= 10
            digits += 1
        space = 12 + self.fontMetrics().horizontalAdvance('9') * digits
        return space

    def updateLineNumberAreaWidth(self, _):
        self.setViewportMargins(self.lineNumberAreaWidth(), 0, 0, 0)

    def updateLineNumberArea(self, rect, dy):
        if dy:
            self.lineNumberArea.scroll(0, dy)
        else:
            self.lineNumberArea.update(0, rect.y(), self.lineNumberArea.width(), rect.height())

        if rect.contains(self.viewport().rect()):
            self.updateLineNumberAreaWidth(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.lineNumberArea.setGeometry(QRect(cr.left(), cr.top(), self.lineNumberAreaWidth(), cr.height()))

    def lineNumberAreaPaintEvent(self, event):
        painter = QPainter(self.lineNumberArea)
        painter.fillRect(event.rect(), QColor("#09090b"))

        block = self.firstVisibleBlock()
        blockNumber = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(blockNumber + 1)
                painter.setPen(QColor("#71717a"))
                if blockNumber == self.textCursor().blockNumber():
                    painter.setPen(QColor("#c084fc"))
                
                painter.drawText(0, top, self.lineNumberArea.width() - 6, self.fontMetrics().height(),
                                 Qt.AlignmentFlag.AlignRight, number)

            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            blockNumber += 1

    def highlightCurrentLine(self):
        extraSelections = []
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            lineColor = QColor("#27272a")
            selection.format.setBackground(lineColor)
            selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extraSelections.append(selection)
        self.setExtraSelections(extraSelections)


class CustomWebEnginePage(QWebEnginePage):
    def __init__(self, log_callback, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.log_callback = log_callback
        try:
            self.featurePermissionRequested.connect(self._handle_feature_permission)
        except Exception:
            pass

    def _handle_feature_permission(self, securityOrigin, feature):
        try:
            self.setFeaturePermission(securityOrigin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)
        except Exception:
            pass

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID):
        if "vectors of different sizes" in message or "linger vector" in message:
            return
        self.log_callback(level, message, lineNumber)

    def javaScriptAlert(self, securityOrigin, msg):
        # 攔截 alert 並轉為後台日誌，避免原生彈窗阻塞
        self.log_callback(QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel, f"[JS Alert Blocked] {msg}", 0)

    def javaScriptConfirm(self, securityOrigin, msg):
        # 攔截 confirm 並自動回傳 True，避免阻塞
        self.log_callback(QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel, f"[JS Confirm Blocked] {msg}", 0)
        return True

    def javaScriptPrompt(self, securityOrigin, msg, defaultValue, result):
        # 攔截 prompt 並自動回傳空字串，避免阻塞
        self.log_callback(QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel, f"[JS Prompt Blocked] {msg}", 0)
        return False

