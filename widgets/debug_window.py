# widgets/debug_window.py
from PyQt6.QtWidgets import QMainWindow, QTextEdit
from PyQt6.QtCore import pyqtSlot

class DebugWindow(QMainWindow):
    """A simple window to display log and debug messages."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Debug-fönster")
        self.setGeometry(150, 150, 800, 500)
        
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.setCentralWidget(self.log_view)

    @pyqtSlot(str)
    def add_log(self, message):
        """Appends a new message to the log view."""
        self.log_view.append(message)
        # Auto-scroll to the bottom
        self.log_view.verticalScrollBar().setValue(self.log_view.verticalScrollBar().maximum())

    def closeEvent(self, event):
        """Hide the window instead of closing it."""
        self.hide()
        event.ignore()
