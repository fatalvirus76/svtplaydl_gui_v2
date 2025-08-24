# main.py
import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSettings
from main_window import MainWindow

def get_styles_path():
    """Gets the absolute path to the styles directory."""
    base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, "styles")

def load_stylesheet(theme_file):
    """Loads an external QSS stylesheet from the styles directory."""
    styles_path = get_styles_path()
    file_path = os.path.join(styles_path, theme_file)
    try:
        with open(file_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        print(f"Stylesheet not found: {file_path}")
        return ""

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # --- NEW: Load last used theme on startup ---
    # Set organization and application name to find the settings file
    QApplication.setOrganizationName("YourAppName")
    QApplication.setApplicationName("SVT-DL-GUI")
    
    settings = QSettings()
    # Read the 'theme' setting, default to 'dark.qss' if not found
    saved_theme = settings.value("theme", "dark.qss")
    
    style_sheet = load_stylesheet(saved_theme)
    if style_sheet:
        app.setStyleSheet(style_sheet)

    window = MainWindow(styles_path=get_styles_path())
    window.show()

    sys.exit(app.exec())
