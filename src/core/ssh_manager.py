"""
SSH/SFTP connection management using paramiko.
"""
import paramiko
from typing import Optional, List, Tuple
import stat
from pathlib import Path


class SSHConnection:
    """Manages an SSH/SFTP connection to a remote host."""

    def __init__(self):
        self.ssh_client: Optional[paramiko.SSHClient] = None
        self.sftp_client: Optional[paramiko.SFTPClient] = None
        self.connected = False
        self.host = ""
        self.username = ""

    def connect(self, host: str, username: str, password: str, port: int = 22) -> Tuple[bool, str]:
        """
        Connect to SSH server.
        Returns: (success: bool, error_message: str)
        """
        try:
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            self.ssh_client.connect(
                hostname=host,
                port=port,
                username=username,
                password=password,
                timeout=10
            )

            # Enable TCP keepalive to prevent connection drops during long transfers
            transport = self.ssh_client.get_transport()
            if transport:
                transport.set_keepalive(30)  # Send keepalive packet every 30 seconds

            self.sftp_client = self.ssh_client.open_sftp()
            self.connected = True
            self.host = host
            self.username = username
            return True, ""

        except paramiko.AuthenticationException:
            return False, "Authentication failed. Check username and password."
        except paramiko.SSHException as e:
            return False, f"SSH connection failed: {str(e)}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def is_connection_alive(self) -> bool:
        """
        Check if the SSH connection is still alive.
        Returns: True if connection is active, False otherwise.
        """
        if not self.connected or not self.ssh_client:
            return False

        try:
            transport = self.ssh_client.get_transport()
            if transport and transport.is_active():
                # Try a simple command to verify connection
                transport.send_ignore()
                return True
        except Exception:
            pass

        return False

    def disconnect(self) -> None:
        """Close SSH/SFTP connection."""
        if self.sftp_client:
            self.sftp_client.close()
            self.sftp_client = None

        if self.ssh_client:
            self.ssh_client.close()
            self.ssh_client = None

        self.connected = False

    def list_directory(self, path: str) -> List[dict]:
        """
        List files and directories at the given path.
        Returns list of dicts with: name, is_dir, size, modified_time
        """
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        try:
            items = []
            for attr in self.sftp_client.listdir_attr(path):
                items.append({
                    'name': attr.filename,
                    'is_dir': stat.S_ISDIR(attr.st_mode),
                    'size': attr.st_size or 0,
                    'modified_time': attr.st_mtime or 0,
                    'permissions': attr.st_mode
                })
            return items
        except Exception as e:
            raise RuntimeError(f"Failed to list directory: {str(e)}")

    def get_file(self, remote_path: str, local_path: str) -> None:
        """Download file from remote to local."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        if not self.is_connection_alive():
            raise RuntimeError("Connection is closed or inactive")

        try:
            self.sftp_client.get(remote_path, local_path)
        except Exception as e:
            # Check if it's a connection issue
            if not self.is_connection_alive():
                raise RuntimeError("Socket is closed")
            raise

    def put_file(self, local_path: str, remote_path: str) -> None:
        """Upload file from local to remote."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        if not self.is_connection_alive():
            raise RuntimeError("Connection is closed or inactive")

        try:
            self.sftp_client.put(local_path, remote_path)
        except Exception as e:
            # Check if it's a connection issue
            if not self.is_connection_alive():
                raise RuntimeError("Socket is closed")
            raise

    def remove_file(self, path: str) -> None:
        """Delete a file on the remote server."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        self.sftp_client.remove(path)

    def remove_directory(self, path: str) -> None:
        """Delete a directory on the remote server (must be empty)."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        self.sftp_client.rmdir(path)

    def make_directory(self, path: str) -> None:
        """Create a directory on the remote server."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        self.sftp_client.mkdir(path)

    def path_exists(self, path: str) -> bool:
        """Check if a path exists on the remote server."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        try:
            self.sftp_client.stat(path)
            return True
        except IOError:
            return False

    def is_directory(self, path: str) -> bool:
        """Check if a path is a directory on the remote server."""
        if not self.sftp_client:
            raise RuntimeError("Not connected")

        try:
            attr = self.sftp_client.stat(path)
            return stat.S_ISDIR(attr.st_mode)
        except IOError:
            return False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
