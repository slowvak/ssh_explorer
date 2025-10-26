"""
SSH connection dialog with saved connections support.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QComboBox, QCheckBox,
    QLabel, QMessageBox, QGroupBox, QWidget
)
from PyQt6.QtCore import Qt
from typing import Optional, Dict
from ..core.credentials import CredentialManager


class SSHDialog(QDialog):
    """Dialog for SSH connection configuration."""

    def __init__(self, credential_manager: CredentialManager, parent=None):
        super().__init__(parent)

        self.credential_manager = credential_manager
        self.connection_info: Optional[Dict[str, str]] = None

        self.setWindowTitle("SSH Connection")
        self.setModal(True)
        self.setMinimumWidth(400)

        self.init_ui()
        self.load_saved_connections()

    def init_ui(self):
        """Initialize the user interface."""
        layout = QVBoxLayout()

        # Saved connections section
        saved_group = QGroupBox("Saved Connections")
        saved_layout = QVBoxLayout()

        self.saved_combo = QComboBox()
        self.saved_combo.addItem("-- New Connection --")
        self.saved_combo.currentIndexChanged.connect(self.on_saved_connection_selected)
        saved_layout.addWidget(self.saved_combo)

        btn_delete_layout = QHBoxLayout()
        self.btn_delete_saved = QPushButton("Delete Selected")
        self.btn_delete_saved.clicked.connect(self.delete_saved_connection)
        btn_delete_layout.addStretch()
        btn_delete_layout.addWidget(self.btn_delete_saved)
        saved_layout.addLayout(btn_delete_layout)

        saved_group.setLayout(saved_layout)
        layout.addWidget(saved_group)

        # Connection details section
        details_group = QGroupBox("Connection Details")
        form_layout = QFormLayout()

        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("e.g., 192.168.1.100 or myserver.com")
        form_layout.addRow("Host:", self.host_input)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("SSH username")
        form_layout.addRow("Username:", self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("SSH password")
        form_layout.addRow("Password:", self.password_input)

        self.port_input = QLineEdit()
        self.port_input.setText("22")
        form_layout.addRow("Port:", self.port_input)

        details_group.setLayout(form_layout)
        layout.addWidget(details_group)

        # Save connection checkbox
        self.save_checkbox = QCheckBox("Remember this connection")
        self.save_checkbox.toggled.connect(self.on_save_toggled)
        layout.addWidget(self.save_checkbox)

        # Friendly name for saved connection
        self.friendly_name_layout = QHBoxLayout()
        self.friendly_name_label = QLabel("Friendly Name:")
        self.friendly_name_input = QLineEdit()
        self.friendly_name_input.setPlaceholderText("e.g., My Home Server")
        self.friendly_name_layout.addWidget(self.friendly_name_label)
        self.friendly_name_layout.addWidget(self.friendly_name_input)

        self.friendly_name_widget = QWidget()
        self.friendly_name_widget.setLayout(self.friendly_name_layout)
        self.friendly_name_widget.setVisible(False)
        layout.addWidget(self.friendly_name_widget)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.btn_connect = QPushButton("Connect")
        self.btn_connect.clicked.connect(self.on_connect)
        self.btn_connect.setDefault(True)
        button_layout.addWidget(self.btn_connect)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        button_layout.addWidget(self.btn_cancel)

        layout.addLayout(button_layout)

        self.setLayout(layout)

    def load_saved_connections(self):
        """Load saved connections into the combo box."""
        try:
            connections = self.credential_manager.load_connections()

            # Clear existing items except the first one
            while self.saved_combo.count() > 1:
                self.saved_combo.removeItem(1)

            # Add saved connections
            for conn in connections:
                self.saved_combo.addItem(conn['friendly_name'], conn)

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to load saved connections: {str(e)}")

    def on_saved_connection_selected(self, index: int):
        """Handle selection of a saved connection."""
        if index == 0:
            # New connection selected
            self.host_input.clear()
            self.username_input.clear()
            self.password_input.clear()
            self.port_input.setText("22")
            return

        conn = self.saved_combo.itemData(index)
        if conn:
            self.host_input.setText(conn['host'])
            self.username_input.setText(conn['username'])
            self.password_input.setText(conn['password'])

    def on_save_toggled(self, checked: bool):
        """Handle save checkbox toggle."""
        self.friendly_name_widget.setVisible(checked)

    def delete_saved_connection(self):
        """Delete the currently selected saved connection."""
        index = self.saved_combo.currentIndex()

        if index == 0:
            QMessageBox.information(self, "Info", "Please select a saved connection to delete.")
            return

        conn = self.saved_combo.itemData(index)
        if not conn:
            return

        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete '{conn['friendly_name']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.credential_manager.delete_connection(conn['friendly_name'])
                self.saved_combo.removeItem(index)
                QMessageBox.information(self, "Success", "Connection deleted successfully.")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to delete connection: {str(e)}")

    def on_connect(self):
        """Handle connect button click."""
        host = self.host_input.text().strip()
        username = self.username_input.text().strip()
        password = self.password_input.text()
        port_str = self.port_input.text().strip()

        # Validation
        if not host:
            QMessageBox.warning(self, "Error", "Please enter a host.")
            return

        if not username:
            QMessageBox.warning(self, "Error", "Please enter a username.")
            return

        if not password:
            QMessageBox.warning(self, "Error", "Please enter a password.")
            return

        try:
            port = int(port_str)
            if port < 1 or port > 65535:
                raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Error", "Please enter a valid port number (1-65535).")
            return

        # Save connection if requested
        if self.save_checkbox.isChecked():
            friendly_name = self.friendly_name_input.text().strip()

            if not friendly_name:
                QMessageBox.warning(self, "Error", "Please enter a friendly name for this connection.")
                return

            try:
                self.credential_manager.save_connection(friendly_name, host, username, password)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to save connection: {str(e)}")
                return

        # Store connection info and accept dialog
        self.connection_info = {
            'host': host,
            'username': username,
            'password': password,
            'port': port,
            'friendly_name': self.friendly_name_input.text().strip() or f"{username}@{host}"
        }

        self.accept()

    def get_connection_info(self) -> Optional[Dict[str, str]]:
        """Get the entered connection information."""
        return self.connection_info
