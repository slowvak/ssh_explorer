"""
Credential storage and encryption for SSH connections.
"""
import json
import os
from pathlib import Path
from typing import List, Dict, Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64


class CredentialManager:
    """Manages encrypted storage of SSH connection credentials."""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(exist_ok=True)
        self.credentials_file = self.config_dir / "connections.enc"
        self.cipher: Optional[Fernet] = None

    def _derive_key(self, password: str, salt: bytes) -> bytes:
        """Derive encryption key from password using PBKDF2."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = kdf.derive(password.encode())
        # Fernet requires base64-encoded key
        return base64.urlsafe_b64encode(key)

    def initialize(self, master_password: str) -> None:
        """Initialize encryption with master password."""
        if not self.credentials_file.exists():
            # Create new encrypted file with random salt
            salt = os.urandom(16)
            key = self._derive_key(master_password, salt)
            self.cipher = Fernet(key)

            # Store salt and empty connections
            data = {
                'salt': salt.hex(),
                'connections': []
            }
            encrypted = self.cipher.encrypt(json.dumps(data).encode())

            with open(self.credentials_file, 'wb') as f:
                # Write salt first, then encrypted data
                f.write(salt)
                f.write(encrypted)
        else:
            # Load existing file
            with open(self.credentials_file, 'rb') as f:
                salt = f.read(16)
                encrypted = f.read()

            key = self._derive_key(master_password, salt)
            self.cipher = Fernet(key)

    def save_connection(self, friendly_name: str, host: str, username: str, password: str) -> None:
        """Save a new SSH connection."""
        if not self.cipher:
            raise RuntimeError("CredentialManager not initialized")

        connections = self.load_connections()

        # Update if exists, otherwise append
        connection = {
            'friendly_name': friendly_name,
            'host': host,
            'username': username,
            'password': password
        }

        # Remove existing connection with same friendly name
        connections = [c for c in connections if c['friendly_name'] != friendly_name]
        connections.append(connection)

        self._save_connections(connections)

    def load_connections(self) -> List[Dict[str, str]]:
        """Load all saved connections."""
        if not self.cipher:
            raise RuntimeError("CredentialManager not initialized")

        if not self.credentials_file.exists():
            return []

        try:
            with open(self.credentials_file, 'rb') as f:
                salt = f.read(16)
                encrypted = f.read()

            decrypted = self.cipher.decrypt(encrypted)
            data = json.loads(decrypted.decode())
            return data.get('connections', [])
        except Exception as e:
            print(f"Error loading connections: {e}")
            return []

    def get_connection(self, friendly_name: str) -> Optional[Dict[str, str]]:
        """Get a specific connection by friendly name."""
        connections = self.load_connections()
        for conn in connections:
            if conn['friendly_name'] == friendly_name:
                return conn
        return None

    def delete_connection(self, friendly_name: str) -> None:
        """Delete a saved connection."""
        connections = self.load_connections()
        connections = [c for c in connections if c['friendly_name'] != friendly_name]
        self._save_connections(connections)

    def _save_connections(self, connections: List[Dict[str, str]]) -> None:
        """Internal method to save connections list."""
        if not self.cipher:
            raise RuntimeError("CredentialManager not initialized")

        with open(self.credentials_file, 'rb') as f:
            salt = f.read(16)

        data = {
            'salt': salt.hex(),
            'connections': connections
        }

        encrypted = self.cipher.encrypt(json.dumps(data).encode())

        with open(self.credentials_file, 'wb') as f:
            f.write(salt)
            f.write(encrypted)
