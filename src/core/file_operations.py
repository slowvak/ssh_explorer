"""
Unified file operations interface for local and remote filesystems.
"""
import os
import shutil
import subprocess
import re
from pathlib import Path
from typing import List, Optional, Callable
from abc import ABC, abstractmethod
from .ssh_manager import SSHConnection


class FileSystemInterface(ABC):
    """Abstract interface for file system operations."""

    @abstractmethod
    def list_directory(self, path: str) -> List[dict]:
        """List contents of a directory."""
        pass

    @abstractmethod
    def delete_file(self, path: str) -> None:
        """Delete a file."""
        pass

    @abstractmethod
    def delete_directory(self, path: str, recursive: bool = False) -> None:
        """Delete a directory."""
        pass

    @abstractmethod
    def make_directory(self, path: str) -> None:
        """Create a directory."""
        pass

    @abstractmethod
    def path_exists(self, path: str) -> bool:
        """Check if path exists."""
        pass

    @abstractmethod
    def is_directory(self, path: str) -> bool:
        """Check if path is a directory."""
        pass

    @abstractmethod
    def get_parent_directory(self, path: str) -> str:
        """Get parent directory of a path."""
        pass


class LocalFileSystem(FileSystemInterface):
    """Local filesystem operations."""

    def list_directory(self, path: str) -> List[dict]:
        """List contents of a local directory."""
        try:
            items = []
            path_obj = Path(path)

            if not path_obj.exists():
                return []

            for item in path_obj.iterdir():
                stat_info = item.stat()
                items.append({
                    'name': item.name,
                    'is_dir': item.is_dir(),
                    'size': stat_info.st_size if item.is_file() else 0,
                    'modified_time': stat_info.st_mtime,
                    'path': str(item)
                })

            return sorted(items, key=lambda x: (not x['is_dir'], x['name'].lower()))

        except PermissionError:
            raise RuntimeError(f"Permission denied: {path}")
        except Exception as e:
            raise RuntimeError(f"Failed to list directory: {str(e)}")

    def delete_file(self, path: str) -> None:
        """Delete a local file."""
        os.remove(path)

    def delete_directory(self, path: str, recursive: bool = False) -> None:
        """Delete a local directory."""
        if recursive:
            shutil.rmtree(path)
        else:
            os.rmdir(path)

    def make_directory(self, path: str) -> None:
        """Create a local directory."""
        os.makedirs(path, exist_ok=True)

    def path_exists(self, path: str) -> bool:
        """Check if local path exists."""
        return os.path.exists(path)

    def is_directory(self, path: str) -> bool:
        """Check if local path is a directory."""
        return os.path.isdir(path)

    def get_parent_directory(self, path: str) -> str:
        """Get parent directory of a local path."""
        return str(Path(path).parent)


class RemoteFileSystem(FileSystemInterface):
    """Remote filesystem operations via SSH."""

    def __init__(self, ssh_connection: SSHConnection):
        self.ssh = ssh_connection

    def list_directory(self, path: str) -> List[dict]:
        """List contents of a remote directory."""
        items = self.ssh.list_directory(path)

        # Add full path to each item
        for item in items:
            item['path'] = os.path.join(path, item['name'])

        return sorted(items, key=lambda x: (not x['is_dir'], x['name'].lower()))

    def delete_file(self, path: str) -> None:
        """Delete a remote file."""
        self.ssh.remove_file(path)

    def delete_directory(self, path: str, recursive: bool = False) -> None:
        """Delete a remote directory."""
        if recursive:
            self._delete_recursive(path)
        else:
            self.ssh.remove_directory(path)

    def _delete_recursive(self, path: str) -> None:
        """Recursively delete a remote directory and its contents."""
        items = self.ssh.list_directory(path)

        for item in items:
            item_path = os.path.join(path, item['name'])
            if item['is_dir']:
                self._delete_recursive(item_path)
            else:
                self.ssh.remove_file(item_path)

        self.ssh.remove_directory(path)

    def make_directory(self, path: str) -> None:
        """Create a remote directory."""
        self.ssh.make_directory(path)

    def path_exists(self, path: str) -> bool:
        """Check if remote path exists."""
        return self.ssh.path_exists(path)

    def is_directory(self, path: str) -> bool:
        """Check if remote path is a directory."""
        return self.ssh.is_directory(path)

    def get_parent_directory(self, path: str) -> str:
        """Get parent directory of a remote path."""
        return os.path.dirname(path) or '/'


class FileTransferManager:
    """Manages file transfers between local and remote systems."""

    @staticmethod
    def copy_file(
        source_fs: FileSystemInterface,
        source_path: str,
        dest_fs: FileSystemInterface,
        dest_path: str,
        ssh_connection: Optional[SSHConnection] = None
    ) -> None:
        """
        Copy a file from source to destination.
        Both filesystems must be the same type or one must be remote.
        """
        source_is_local = isinstance(source_fs, LocalFileSystem)
        dest_is_local = isinstance(dest_fs, LocalFileSystem)

        if source_is_local and dest_is_local:
            # Local to local
            shutil.copy2(source_path, dest_path)

        elif source_is_local and not dest_is_local:
            # Local to remote
            if not ssh_connection:
                raise RuntimeError("SSH connection required for remote transfer")
            ssh_connection.put_file(source_path, dest_path)

        elif not source_is_local and dest_is_local:
            # Remote to local
            if not ssh_connection:
                raise RuntimeError("SSH connection required for remote transfer")
            ssh_connection.get_file(source_path, dest_path)

        else:
            raise RuntimeError("Remote to remote transfers not supported")

    @staticmethod
    def copy_directory(
        source_fs: FileSystemInterface,
        source_path: str,
        dest_fs: FileSystemInterface,
        dest_path: str,
        ssh_connection: Optional[SSHConnection] = None
    ) -> None:
        """
        Recursively copy a directory from source to destination.
        """
        # Create destination directory
        if not dest_fs.path_exists(dest_path):
            dest_fs.make_directory(dest_path)

        # List source directory
        items = source_fs.list_directory(source_path)

        for item in items:
            src_item_path = item['path']
            dest_item_path = os.path.join(dest_path, item['name'])

            if item['is_dir']:
                # Recursive copy for directories
                FileTransferManager.copy_directory(
                    source_fs, src_item_path,
                    dest_fs, dest_item_path,
                    ssh_connection
                )
            else:
                # Copy file
                FileTransferManager.copy_file(
                    source_fs, src_item_path,
                    dest_fs, dest_item_path,
                    ssh_connection
                )

    @staticmethod
    def rsync_transfer(
        source_paths: List[str],
        dest_path: str,
        ssh_connection: SSHConnection,
        source_is_remote: bool,
        progress_callback: Optional[Callable[[str, int, int], None]] = None
    ) -> None:
        """
        Use rsync to transfer files between local and remote systems.

        NOTE: rsync requires SSH key-based authentication to be set up between
        the local and remote systems. Password authentication is not supported
        with rsync.

        Args:
            source_paths: List of source file/directory paths
            dest_path: Destination directory path
            ssh_connection: SSH connection to use (only for host/username info)
            source_is_remote: True if source is remote, False if destination is remote
            progress_callback: Optional callback(filename, current, total) for progress updates
        """
        if not ssh_connection or not ssh_connection.connected:
            raise RuntimeError("SSH connection required for rsync")

        # Check if rsync is available
        try:
            subprocess.run(['rsync', '--version'], capture_output=True, check=True)
        except FileNotFoundError:
            raise RuntimeError(
                "rsync command not found. Please install rsync:\n"
                "- macOS: brew install rsync\n"
                "- Ubuntu/Debian: sudo apt-get install rsync\n"
                "- Windows: Install via WSL or Cygwin"
            )

        # Build rsync command
        # Note: Using -e ssh with ControlMaster options to reuse existing SSH connection would be ideal,
        # but for simplicity we rely on SSH key authentication being configured
        rsync_cmd = [
            'rsync',
            '-avz',  # archive mode, verbose, compress
            '--progress',  # show progress
            '-e', f'ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null',
        ]

        if source_is_remote:
            # Remote to local
            for source_path in source_paths:
                remote_source = f"{ssh_connection.username}@{ssh_connection.host}:{source_path}"
                rsync_cmd_full = rsync_cmd + [remote_source, dest_path]

                FileTransferManager._run_rsync_with_progress(
                    rsync_cmd_full, progress_callback
                )
        else:
            # Local to remote
            remote_dest = f"{ssh_connection.username}@{ssh_connection.host}:{dest_path}"
            rsync_cmd_full = rsync_cmd + source_paths + [remote_dest]

            FileTransferManager._run_rsync_with_progress(
                rsync_cmd_full, progress_callback
            )

    @staticmethod
    def _run_rsync_with_progress(
        rsync_cmd: List[str],
        progress_callback: Optional[Callable[[str, int, int], None]] = None
    ) -> None:
        """
        Execute rsync command and parse progress output.

        Args:
            rsync_cmd: Complete rsync command as list
            progress_callback: Optional callback for progress updates
        """
        try:
            process = subprocess.Popen(
                rsync_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                bufsize=1
            )

            current_file = ""
            files_transferred = 0
            total_files = 0

            # Pattern to match rsync progress lines
            progress_pattern = re.compile(r'^\s*(\d+)\s+(\d+)%')
            file_pattern = re.compile(r'^(.+)$')

            for line in process.stdout:
                line = line.strip()

                if not line:
                    continue

                # Check if this is a progress line
                progress_match = progress_pattern.match(line)
                if progress_match:
                    continue

                # Check if this is a file name line (not progress)
                if '/' in line or line.endswith(('/', '\\')):
                    current_file = line
                    files_transferred += 1

                    if progress_callback and current_file:
                        # We don't know total files with rsync, estimate as we go
                        progress_callback(current_file, files_transferred, max(files_transferred, 1))

            # Wait for process to complete
            return_code = process.wait()

            if return_code != 0:
                stderr = process.stderr.read()
                raise RuntimeError(f"rsync failed with code {return_code}: {stderr}")

        except FileNotFoundError:
            raise RuntimeError("rsync command not found. Please install rsync on your system.")
        except Exception as e:
            raise RuntimeError(f"rsync transfer failed: {str(e)}")
