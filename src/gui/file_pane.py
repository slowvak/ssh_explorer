"""
File browser pane widget with tree view and path input.
"""
import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QLineEdit, QPushButton, QMessageBox, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal, QMimeData
from PyQt6.QtGui import QDrag, QIcon
from typing import Optional
from ..core.file_operations import FileSystemInterface, LocalFileSystem


class FilePane(QWidget):
    """File browser pane with tree view and navigation."""

    # Signal emitted when files are dropped onto this pane
    files_dropped = pyqtSignal(list, object)  # List of paths, destination FilePane

    def __init__(self, parent=None):
        super().__init__(parent)

        self.file_system: Optional[FileSystemInterface] = LocalFileSystem()
        self.current_path = str(Path.home())
        self.is_remote = False
        self.connection_name = "Local"

        self.init_ui()
        self.refresh()

    def init_ui(self):
        """Initialize the user interface."""
        layout = QVBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)

        # Path input and navigation bar
        nav_layout = QHBoxLayout()

        self.path_input = QLineEdit()
        self.path_input.setText(self.current_path)
        self.path_input.returnPressed.connect(self.navigate_to_path)
        nav_layout.addWidget(self.path_input)

        self.btn_go = QPushButton("Go")
        self.btn_go.clicked.connect(self.navigate_to_path)
        nav_layout.addWidget(self.btn_go)

        self.btn_up = QPushButton("Up")
        self.btn_up.clicked.connect(self.navigate_up)
        nav_layout.addWidget(self.btn_up)

        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self.refresh)
        nav_layout.addWidget(self.btn_refresh)

        layout.addLayout(nav_layout)

        # File tree view
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Size", "Type"])
        self.tree.setColumnWidth(0, 250)
        self.tree.setColumnWidth(1, 100)
        self.tree.itemDoubleClicked.connect(self.on_item_double_clicked)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)

        # Override drag/drop events
        self.tree.startDrag = self.start_drag
        self.tree.dragEnterEvent = self.drag_enter_event
        self.tree.dragMoveEvent = self.drag_move_event
        self.tree.dropEvent = self.drop_event

        layout.addWidget(self.tree)

        # Status label
        self.status_label = QLineEdit()
        self.status_label.setReadOnly(True)
        self.status_label.setText(f"Connected: {self.connection_name}")
        layout.addWidget(self.status_label)

        self.setLayout(layout)

    def set_file_system(self, file_system: FileSystemInterface, connection_name: str = "Local", is_remote: bool = False):
        """Set the file system interface for this pane."""
        self.file_system = file_system
        self.connection_name = connection_name
        self.is_remote = is_remote
        self.status_label.setText(f"Connected: {connection_name}")

        # Set initial path based on system type
        if is_remote:
            self.current_path = "/"
        else:
            self.current_path = str(Path.home())

        self.path_input.setText(self.current_path)
        self.refresh()

    def refresh(self):
        """Refresh the file list."""
        if not self.file_system:
            return

        self.tree.clear()

        try:
            items = self.file_system.list_directory(self.current_path)

            for item in items:
                tree_item = QTreeWidgetItem()
                tree_item.setText(0, item['name'])

                if item['is_dir']:
                    tree_item.setText(1, "")
                    tree_item.setText(2, "Folder")
                    tree_item.setIcon(0, self.style().standardIcon(self.style().StandardPixmap.SP_DirIcon))
                else:
                    size_str = self.format_size(item['size'])
                    tree_item.setText(1, size_str)
                    tree_item.setText(2, "File")
                    tree_item.setIcon(0, self.style().standardIcon(self.style().StandardPixmap.SP_FileIcon))

                # Store full path in item data
                tree_item.setData(0, Qt.ItemDataRole.UserRole, item['path'])
                tree_item.setData(1, Qt.ItemDataRole.UserRole, item['is_dir'])

                self.tree.addTopLevelItem(tree_item)

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to list directory: {str(e)}")

    def navigate_to_path(self):
        """Navigate to the path entered in the path input."""
        new_path = self.path_input.text().strip()

        if not new_path:
            return

        if not self.file_system.path_exists(new_path):
            QMessageBox.warning(self, "Error", f"Path does not exist: {new_path}")
            self.path_input.setText(self.current_path)
            return

        if not self.file_system.is_directory(new_path):
            QMessageBox.warning(self, "Error", f"Not a directory: {new_path}")
            self.path_input.setText(self.current_path)
            return

        self.current_path = new_path
        self.refresh()

    def navigate_up(self):
        """Navigate to parent directory."""
        parent = self.file_system.get_parent_directory(self.current_path)

        if parent != self.current_path:
            self.current_path = parent
            self.path_input.setText(self.current_path)
            self.refresh()

    def on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle double-click on tree item."""
        is_dir = item.data(1, Qt.ItemDataRole.UserRole)

        if is_dir:
            path = item.data(0, Qt.ItemDataRole.UserRole)
            self.current_path = path
            self.path_input.setText(self.current_path)
            self.refresh()

    def get_selected_paths(self) -> list:
        """Get list of selected file/folder paths."""
        selected_items = self.tree.selectedItems()
        paths = []

        for item in selected_items:
            path = item.data(0, Qt.ItemDataRole.UserRole)
            paths.append(path)

        return paths

    def show_context_menu(self, position):
        """Show context menu for selected items."""
        menu = QMenu()
        delete_action = menu.addAction("Delete")

        action = menu.exec(self.tree.viewport().mapToGlobal(position))

        if action == delete_action:
            self.delete_selected()

    def delete_selected(self):
        """Delete selected files/folders."""
        selected_paths = self.get_selected_paths()

        if not selected_paths:
            return

        # Confirm deletion
        msg = f"Are you sure you want to delete {len(selected_paths)} item(s)?"
        reply = QMessageBox.question(
            self, "Confirm Delete", msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Emit signal to parent to handle deletion
        self.parent().delete_items(self, selected_paths)

    def start_drag(self, supported_actions):
        """Start drag operation with selected items."""
        selected_paths = self.get_selected_paths()

        if not selected_paths:
            return

        drag = QDrag(self.tree)
        mime_data = QMimeData()

        # Store paths as text
        mime_data.setText("\n".join(selected_paths))

        # Store reference to source pane
        mime_data.setProperty("source_pane", self)

        drag.setMimeData(mime_data)
        drag.exec(Qt.DropAction.CopyAction)

    def drag_enter_event(self, event):
        """Handle drag enter event."""
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def drag_move_event(self, event):
        """Handle drag move event."""
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def drop_event(self, event):
        """Handle drop event."""
        if event.mimeData().hasText():
            source_pane = event.mimeData().property("source_pane")

            if source_pane and source_pane != self:
                paths = event.mimeData().text().split("\n")
                self.files_dropped.emit(paths, self)
                event.acceptProposedAction()

    @staticmethod
    def format_size(size: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"
