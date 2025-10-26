"""
Dialog for handling file conflicts during copy operations.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton,
    QButtonGroup, QRadioButton, QGroupBox
)
from PyQt6.QtCore import Qt


class ConflictResolutionDialog(QDialog):
    """Dialog for choosing how to handle existing files."""

    SKIP_ALL = 0
    SKIP_IF_NEWER = 1
    OVERWRITE_ALL = 2

    def __init__(self, conflict_count: int, total_count: int, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Files Already Exist")
        self.setModal(True)
        self.setMinimumWidth(450)

        self.resolution = self.OVERWRITE_ALL  # Default

        self.init_ui(conflict_count, total_count)

    def init_ui(self, conflict_count: int, total_count: int):
        """Initialize the user interface."""
        layout = QVBoxLayout()

        # Message
        message = QLabel(
            f"<b>{conflict_count}</b> of <b>{total_count}</b> file(s) already exist at the destination.\n\n"
            "How would you like to proceed?"
        )
        message.setWordWrap(True)
        layout.addWidget(message)

        # Options group
        options_group = QGroupBox("Choose an option:")
        options_layout = QVBoxLayout()

        self.button_group = QButtonGroup()

        # Option 1: Skip All
        self.radio_skip_all = QRadioButton("Skip All - Don't copy any existing files")
        self.button_group.addButton(self.radio_skip_all, self.SKIP_ALL)
        options_layout.addWidget(self.radio_skip_all)

        # Option 2: Skip if newer
        self.radio_skip_newer = QRadioButton(
            "Skip if target date is same or newer - Only copy if source is newer"
        )
        self.button_group.addButton(self.radio_skip_newer, self.SKIP_IF_NEWER)
        options_layout.addWidget(self.radio_skip_newer)

        # Option 3: Overwrite all
        self.radio_overwrite = QRadioButton("Overwrite All - Replace all existing files")
        self.radio_overwrite.setChecked(True)  # Default selection
        self.button_group.addButton(self.radio_overwrite, self.OVERWRITE_ALL)
        options_layout.addWidget(self.radio_overwrite)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)

        # Buttons
        btn_ok = QPushButton("OK")
        btn_ok.clicked.connect(self.on_ok)
        btn_ok.setDefault(True)
        layout.addWidget(btn_ok)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        layout.addWidget(btn_cancel)

        self.setLayout(layout)

    def on_ok(self):
        """Handle OK button click."""
        self.resolution = self.button_group.checkedId()
        self.accept()

    def get_resolution(self) -> int:
        """Get the selected resolution option."""
        return self.resolution
