"""
Main application window with dual file panes.
"""
import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QToolBar, QPushButton, QMessageBox, QProgressDialog,
    QInputDialog, QSplitter, QLineEdit, QDialog, QCheckBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QAction
from .file_pane import FilePane
from .ssh_dialog import SSHDialog
from .conflict_dialog import ConflictResolutionDialog
from ..core.ssh_manager import SSHConnection
from ..core.file_operations import (
    LocalFileSystem, RemoteFileSystem, FileTransferManager
)
from ..core.credentials import CredentialManager


class TransferThread(QThread):
    """Background thread for file transfers."""

    progress = pyqtSignal(str)
    progress_count = pyqtSignal(int, int)  # current, total
    conflict_detected = pyqtSignal(int, int)  # conflict_count, total_count
    finished = pyqtSignal(bool, str)

    def __init__(self, source_fs, source_paths, dest_fs, dest_path, ssh_conn, use_rsync=False, source_is_remote=False):
        super().__init__()
        self.source_fs = source_fs
        self.source_paths = source_paths
        self.dest_fs = dest_fs
        self.dest_path = dest_path
        self.ssh_conn = ssh_conn
        self.use_rsync = use_rsync
        self.source_is_remote = source_is_remote
        self.current_file_count = 0
        self.total_file_count = 0
        self.resolution_mode = ConflictResolutionDialog.OVERWRITE_ALL
        self.conflict_files = []  # Store list of (source_path, dest_path, source_mtime, dest_mtime)
        self.resolution_received = False

    def count_files(self, path):
        """Recursively count files in a path."""
        count = 0
        if self.source_fs.is_directory(path):
            try:
                items = self.source_fs.list_directory(path)
                for item in items:
                    if item['is_dir']:
                        count += self.count_files(item['path'])
                    else:
                        count += 1
            except:
                pass
        else:
            count = 1
        return count

    def check_conflicts(self, source_path, dest_path):
        """Check for file conflicts and store them."""
        if self.source_fs.is_directory(source_path):
            try:
                items = self.source_fs.list_directory(source_path)
                for item in items:
                    src_item_path = item['path']
                    dest_item_path = os.path.join(dest_path, item['name'])

                    if item['is_dir']:
                        # Recursive check for directories
                        self.check_conflicts(src_item_path, dest_item_path)
                    else:
                        # Check if file exists at destination
                        if self.dest_fs.path_exists(dest_item_path):
                            source_mtime = item.get('modified_time', 0)

                            # Get destination file info
                            dest_items = self.dest_fs.list_directory(self.dest_fs.get_parent_directory(dest_item_path))
                            dest_mtime = 0
                            for dest_item in dest_items:
                                if dest_item['name'] == item['name']:
                                    dest_mtime = dest_item.get('modified_time', 0)
                                    break

                            self.conflict_files.append((src_item_path, dest_item_path, source_mtime, dest_mtime))
            except:
                pass
        else:
            # Check single file
            if self.dest_fs.path_exists(dest_path):
                # Get source file info
                source_mtime = 0
                try:
                    parent_dir = self.source_fs.get_parent_directory(source_path)
                    items = self.source_fs.list_directory(parent_dir)
                    filename = os.path.basename(source_path)
                    for item in items:
                        if item['name'] == filename:
                            source_mtime = item.get('modified_time', 0)
                            break
                except:
                    pass

                # Get destination file info
                dest_mtime = 0
                try:
                    parent_dir = self.dest_fs.get_parent_directory(dest_path)
                    items = self.dest_fs.list_directory(parent_dir)
                    filename = os.path.basename(dest_path)
                    for item in items:
                        if item['name'] == filename:
                            dest_mtime = item.get('modified_time', 0)
                            break
                except:
                    pass

                self.conflict_files.append((source_path, dest_path, source_mtime, dest_mtime))

    def should_skip_file(self, source_path, dest_path, source_mtime, dest_mtime):
        """Determine if file should be skipped based on resolution mode."""
        if self.resolution_mode == ConflictResolutionDialog.SKIP_ALL:
            return True
        elif self.resolution_mode == ConflictResolutionDialog.SKIP_IF_NEWER:
            # Skip if destination is same or newer
            return dest_mtime >= source_mtime
        else:  # OVERWRITE_ALL
            return False

    def copy_with_progress(self, source_path, dest_path):
        """Copy a file or directory with progress updates."""
        if self.source_fs.is_directory(source_path):
            # Create destination directory
            if not self.dest_fs.path_exists(dest_path):
                self.dest_fs.make_directory(dest_path)

            # List source directory
            items = self.source_fs.list_directory(source_path)

            for item in items:
                src_item_path = item['path']
                dest_item_path = os.path.join(dest_path, item['name'])

                if item['is_dir']:
                    # Recursive copy for directories
                    self.copy_with_progress(src_item_path, dest_item_path)
                else:
                    # Check if file should be skipped
                    should_skip = False
                    source_mtime = item.get('modified_time', 0)
                    dest_mtime = 0

                    if self.dest_fs.path_exists(dest_item_path):
                        # Get destination file modification time
                        try:
                            dest_parent = self.dest_fs.get_parent_directory(dest_item_path)
                            dest_items = self.dest_fs.list_directory(dest_parent)
                            for dest_item in dest_items:
                                if dest_item['name'] == item['name']:
                                    dest_mtime = dest_item.get('modified_time', 0)
                                    break
                        except:
                            pass

                        should_skip = self.should_skip_file(src_item_path, dest_item_path, source_mtime, dest_mtime)

                    # Copy file with progress
                    self.current_file_count += 1

                    if should_skip:
                        self.progress.emit(f"Skipping: {item['name']}")
                    else:
                        self.progress.emit(f"Copying: {item['name']}")

                        FileTransferManager.copy_file(
                            self.source_fs, src_item_path,
                            self.dest_fs, dest_item_path,
                            self.ssh_conn
                        )

                    self.progress_count.emit(self.current_file_count, self.total_file_count)
        else:
            # Copy single file
            should_skip = False
            source_mtime = 0
            dest_mtime = 0

            if self.dest_fs.path_exists(dest_path):
                # Get source file modification time
                try:
                    parent_dir = self.source_fs.get_parent_directory(source_path)
                    items = self.source_fs.list_directory(parent_dir)
                    filename = os.path.basename(source_path)
                    for item in items:
                        if item['name'] == filename:
                            source_mtime = item.get('modified_time', 0)
                            break
                except:
                    pass

                # Get destination file modification time
                try:
                    parent_dir = self.dest_fs.get_parent_directory(dest_path)
                    items = self.dest_fs.list_directory(parent_dir)
                    filename = os.path.basename(dest_path)
                    for item in items:
                        if item['name'] == filename:
                            dest_mtime = item.get('modified_time', 0)
                            break
                except:
                    pass

                should_skip = self.should_skip_file(source_path, dest_path, source_mtime, dest_mtime)

            self.current_file_count += 1
            filename = os.path.basename(source_path)

            if should_skip:
                self.progress.emit(f"Skipping: {filename}")
            else:
                self.progress.emit(f"Copying: {filename}")

                FileTransferManager.copy_file(
                    self.source_fs, source_path,
                    self.dest_fs, dest_path,
                    self.ssh_conn
                )

            self.progress_count.emit(self.current_file_count, self.total_file_count)

    def run(self):
        """Execute file transfer."""
        try:
            if self.use_rsync:
                # Use rsync for transfer
                self.progress.emit("Using rsync for transfer...")

                def progress_callback(filename, current, total):
                    """Callback for rsync progress."""
                    self.progress.emit(f"Copying: {filename}")
                    self.progress_count.emit(current, total)

                FileTransferManager.rsync_transfer(
                    self.source_paths,
                    self.dest_path,
                    self.ssh_conn,
                    self.source_is_remote,
                    progress_callback
                )

                self.finished.emit(True, "Transfer completed using rsync")

            else:
                # Use traditional SFTP transfer
                # First, count total files
                self.progress.emit("Counting files...")
                for source_path in self.source_paths:
                    self.total_file_count += self.count_files(source_path)

                # Check for conflicts
                self.progress.emit("Checking for existing files...")
                for source_path in self.source_paths:
                    filename = os.path.basename(source_path)
                    dest_file_path = os.path.join(self.dest_path, filename)
                    self.check_conflicts(source_path, dest_file_path)

                # If conflicts found, emit signal and wait for resolution
                if self.conflict_files:
                    conflict_count = len(self.conflict_files)
                    self.conflict_detected.emit(conflict_count, self.total_file_count)

                    # Wait for resolution from main thread
                    import time
                    while not self.resolution_received:
                        time.sleep(0.1)

                self.progress.emit(f"Copying {self.total_file_count} file(s)...")

                # Now copy all files with progress
                for source_path in self.source_paths:
                    filename = os.path.basename(source_path)
                    dest_file_path = os.path.join(self.dest_path, filename)
                    self.copy_with_progress(source_path, dest_file_path)

                self.finished.emit(True, f"Transfer completed: {self.total_file_count} file(s) copied")

        except Exception as e:
            self.finished.emit(False, str(e))


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle("SSH File Explorer")
        self.setGeometry(100, 100, 1200, 700)

        # Initialize credential manager
        self.credential_manager = CredentialManager()
        self.init_credential_manager()

        # SSH connections for each pane
        self.left_ssh: SSHConnection = None
        self.right_ssh: SSHConnection = None

        # Transfer options
        self.use_rsync = False

        self.init_ui()

    def init_credential_manager(self):
        """Initialize credential manager with master password."""
        # Check if credentials file exists
        config_dir = Path("config")
        credentials_file = config_dir / "connections.enc"

        if credentials_file.exists():
            # Ask for master password
            while True:
                password, ok = QInputDialog.getText(
                    self, "Master Password",
                    "Enter master password to unlock saved connections:",
                    QLineEdit.EchoMode.Password
                )

                if not ok:
                    # User cancelled - exit application
                    import sys
                    sys.exit(0)

                try:
                    self.credential_manager.initialize(password)
                    break
                except Exception:
                    QMessageBox.warning(
                        self, "Error",
                        "Incorrect password. Please try again."
                    )
        else:
            # Create new master password
            password, ok = QInputDialog.getText(
                self, "Create Master Password",
                "Create a master password to protect saved connections:\n"
                "(You will need this password to access saved connections)",
                QLineEdit.EchoMode.Password
            )

            if not ok or not password:
                # User cancelled - exit application
                import sys
                sys.exit(0)

            self.credential_manager.initialize(password)

    def init_ui(self):
        """Initialize the user interface."""
        # Create toolbar
        toolbar = QToolBar()
        self.addToolBar(toolbar)

        # SSH buttons for each pane
        btn_left_ssh = QPushButton("Left SSH")
        btn_left_ssh.clicked.connect(lambda: self.open_ssh_dialog("left"))
        toolbar.addWidget(btn_left_ssh)

        btn_right_ssh = QPushButton("Right SSH")
        btn_right_ssh.clicked.connect(lambda: self.open_ssh_dialog("right"))
        toolbar.addWidget(btn_right_ssh)

        toolbar.addSeparator()

        # Disconnect buttons
        btn_left_disconnect = QPushButton("Disconnect Left")
        btn_left_disconnect.clicked.connect(lambda: self.disconnect_pane("left"))
        toolbar.addWidget(btn_left_disconnect)

        btn_right_disconnect = QPushButton("Disconnect Right")
        btn_right_disconnect.clicked.connect(lambda: self.disconnect_pane("right"))
        toolbar.addWidget(btn_right_disconnect)

        toolbar.addSeparator()

        # Rsync option
        self.rsync_checkbox = QCheckBox("Use rsync for transfers")
        self.rsync_checkbox.setToolTip("Use rsync instead of SFTP for faster transfers with large files")
        self.rsync_checkbox.stateChanged.connect(self.on_rsync_toggled)
        toolbar.addWidget(self.rsync_checkbox)

        # Create central widget with dual panes
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout()
        central_widget.setLayout(layout)

        # Use splitter for resizable panes
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left pane
        self.left_pane = FilePane()
        self.left_pane.files_dropped.connect(self.handle_files_dropped)
        splitter.addWidget(self.left_pane)

        # Right pane
        self.right_pane = FilePane()
        self.right_pane.files_dropped.connect(self.handle_files_dropped)
        splitter.addWidget(self.right_pane)

        layout.addWidget(splitter)

    def open_ssh_dialog(self, pane: str):
        """Open SSH connection dialog for specified pane."""
        dialog = SSHDialog(self.credential_manager, self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            conn_info = dialog.get_connection_info()

            if conn_info:
                self.connect_ssh(pane, conn_info)

    def connect_ssh(self, pane: str, conn_info: dict):
        """Establish SSH connection for specified pane."""
        # Show progress dialog
        progress = QMessageBox(self)
        progress.setWindowTitle("Connecting")
        progress.setText(f"Connecting to {conn_info['host']}...")
        progress.setStandardButtons(QMessageBox.StandardButton.NoButton)
        progress.show()

        # Create SSH connection
        ssh = SSHConnection()
        success, error_msg = ssh.connect(
            conn_info['host'],
            conn_info['username'],
            conn_info['password'],
            conn_info.get('port', 22)
        )

        progress.close()

        if success:
            # Create remote file system
            remote_fs = RemoteFileSystem(ssh)

            # Set file system for the pane
            if pane == "left":
                if self.left_ssh:
                    self.left_ssh.disconnect()
                self.left_ssh = ssh
                self.left_pane.set_file_system(
                    remote_fs,
                    conn_info['friendly_name'],
                    is_remote=True
                )
            else:
                if self.right_ssh:
                    self.right_ssh.disconnect()
                self.right_ssh = ssh
                self.right_pane.set_file_system(
                    remote_fs,
                    conn_info['friendly_name'],
                    is_remote=True
                )
        else:
            QMessageBox.critical(
                self, "Connection Failed",
                f"Failed to connect: {error_msg}"
            )

    def disconnect_pane(self, pane: str):
        """Disconnect SSH connection for specified pane."""
        if pane == "left":
            if self.left_ssh:
                self.left_ssh.disconnect()
                self.left_ssh = None
                self.left_pane.set_file_system(LocalFileSystem(), "Local", is_remote=False)
        else:
            if self.right_ssh:
                self.right_ssh.disconnect()
                self.right_ssh = None
                self.right_pane.set_file_system(LocalFileSystem(), "Local", is_remote=False)

    def on_rsync_toggled(self, state):
        """Handle rsync checkbox toggle."""
        self.use_rsync = (state == Qt.CheckState.Checked.value)

        if self.use_rsync:
            # Show informational message about rsync requirements
            QMessageBox.information(
                self, "Rsync Requirements",
                "Rsync requires SSH key-based authentication to be configured.\n\n"
                "Make sure you have:\n"
                "1. Generated SSH keys (ssh-keygen)\n"
                "2. Copied your public key to the remote server (ssh-copy-id)\n\n"
                "If SSH keys are not set up, the transfer will fail or prompt for a password.\n\n"
                "Benefits of rsync:\n"
                "- Faster transfers with compression\n"
                "- Resume capability for interrupted transfers\n"
                "- Efficient for large files and directories"
            )

    def handle_files_dropped(self, source_paths: list, dest_pane: FilePane):
        """Handle file drop operation."""
        # Determine source pane
        if dest_pane == self.left_pane:
            source_pane = self.right_pane
            dest_ssh = self.left_ssh
            source_ssh = self.right_ssh
        else:
            source_pane = self.left_pane
            dest_ssh = self.right_ssh
            source_ssh = self.left_ssh

        # Confirm transfer
        msg = f"Copy {len(source_paths)} item(s) from {source_pane.connection_name} to {dest_pane.connection_name}?"
        reply = QMessageBox.question(
            self, "Confirm Copy", msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Determine SSH connection to use
        ssh_conn = dest_ssh if dest_ssh else source_ssh

        # Determine if source is remote
        source_is_remote = isinstance(source_pane.file_system, RemoteFileSystem)

        # Validate rsync usage
        if self.use_rsync and not ssh_conn:
            QMessageBox.warning(
                self, "Rsync Error",
                "Rsync requires at least one pane to be connected via SSH."
            )
            return

        # Create progress dialog with a proper range (will be set when we know total files)
        progress = QProgressDialog("Counting files...", "Cancel", 0, 100, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setCancelButton(None)
        progress.setValue(0)
        progress.show()

        # Create transfer thread
        self.transfer_thread = TransferThread(
            source_pane.file_system,
            source_paths,
            dest_pane.file_system,
            dest_pane.current_path,
            ssh_conn,
            use_rsync=self.use_rsync,
            source_is_remote=source_is_remote
        )

        # Connect progress signals
        self.transfer_thread.progress.connect(lambda msg: progress.setLabelText(msg))

        def update_progress(current, total):
            """Update progress bar with current/total file count."""
            progress.setMaximum(total)
            progress.setValue(current)
            progress.setLabelText(f"Copying file {current} of {total}...")

        self.transfer_thread.progress_count.connect(update_progress)

        # Connect conflict detection signal
        self.transfer_thread.conflict_detected.connect(
            lambda conflict_count, total_count: self.handle_conflict_detected(
                conflict_count, total_count, self.transfer_thread
            )
        )

        self.transfer_thread.finished.connect(
            lambda success, msg: self.on_transfer_finished(success, msg, progress, dest_pane)
        )

        self.transfer_thread.start()

    def on_transfer_finished(self, success: bool, message: str, progress: QProgressDialog, dest_pane: FilePane):
        """Handle transfer completion."""
        progress.close()

        if success:
            dest_pane.refresh()
        else:
            QMessageBox.critical(self, "Error", f"Transfer failed: {message}")

    def handle_conflict_detected(self, conflict_count: int, total_count: int, thread: TransferThread):
        """Handle conflict detection by showing resolution dialog."""
        dialog = ConflictResolutionDialog(conflict_count, total_count, self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            resolution = dialog.get_resolution()
            thread.resolution_mode = resolution
            thread.resolution_received = True
            print(f"User selected resolution mode: {resolution}")
        else:
            # User cancelled - abort the transfer
            thread.terminate()
            print("Transfer cancelled by user")

    def delete_items(self, pane: FilePane, paths: list):
        """Delete selected items."""
        try:
            for path in paths:
                if pane.file_system.is_directory(path):
                    pane.file_system.delete_directory(path, recursive=True)
                else:
                    pane.file_system.delete_file(path)

            pane.refresh()

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to delete items: {str(e)}")

    def closeEvent(self, event):
        """Handle application close event."""
        # Disconnect SSH connections
        if self.left_ssh:
            self.left_ssh.disconnect()
        if self.right_ssh:
            self.right_ssh.disconnect()

        event.accept()


# Fix import for QDialog in open_ssh_dialog method
from PyQt6.QtWidgets import QDialog
