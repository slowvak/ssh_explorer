#!/usr/bin/env python3
"""
SSH File Explorer - Main entry point
A dual-pane file explorer with SSH support for managing local and remote files.
"""
import sys
from PyQt6.QtWidgets import QApplication
from src.gui.main_window import MainWindow


def main():
    """Main application entry point."""
    app = QApplication(sys.argv)
    app.setApplicationName("SSH File Explorer")
    app.setOrganizationName("SSH Explorer")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
