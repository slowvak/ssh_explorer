# SSH File Explorer

A cross-platform dual-pane file explorer with SSH support for managing local and remote filesystems.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)

## Features

- **Dual-Pane Interface**: Side-by-side file browsers for easy file management
- **SSH Support**: Connect to remote servers via SSH/SFTP
- **Drag-and-Drop**: Copy files and folders between panes by dragging
- **Local and Remote**: Each pane can be either local or remote (SSH)
- **Saved Connections**: Store SSH credentials securely with encryption
- **File Operations**:
  - Browse files and folders graphically
  - Navigate using path input or double-click
  - Copy files/folders between local and remote systems
  - Delete files and folders (with recursive deletion)
- **Secure**: All saved credentials encrypted using Fernet encryption
- **Cross-Platform**: Works on Windows, macOS, and Linux

## Installation

### Requirements

- Python 3.8 or higher
- pip (Python package installer)

### Setup

1. Clone or download this repository
2. Install dependencies:

```bash
# Create and activate virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install required packages
pip install -r requirements.txt
```

## Usage

### Starting the Application

```bash
python main.py
```

On first launch, you'll be prompted to create a master password. This password protects your saved SSH connections.

### Connecting to SSH

1. Click the **"Left SSH"** or **"Right SSH"** button in the toolbar
2. Enter connection details:
   - **Host**: IP address (e.g., 192.168.1.100) or hostname (e.g., myserver.com)
   - **Username**: SSH username
   - **Password**: SSH password
   - **Port**: SSH port (default: 22)
3. Optionally check **"Remember this connection"** and provide a friendly name
4. Click **"Connect"**

### Navigating Files

- **Double-click** a folder to open it
- **Type a path** in the path input box and press Enter or click "Go"
- Click **"Up"** to go to parent directory
- Click **"Refresh"** to reload the current directory

### Copying Files

1. Select one or more files/folders in either pane
2. **Drag** them to the other pane
3. Confirm the copy operation

You can copy:
- From local to remote
- From remote to local
- From local to local (if both panes are local)

### Deleting Files

1. **Right-click** on files/folders in a pane
2. Select **"Delete"** from the context menu
3. Confirm the deletion

Or use the keyboard shortcut (if configured).

### Managing Saved Connections

- Saved connections appear in the SSH dialog dropdown
- Select a saved connection to auto-fill credentials
- Click **"Delete Selected"** to remove a saved connection

### Disconnecting

Click **"Disconnect Left"** or **"Disconnect Right"** in the toolbar to close an SSH connection and return to local filesystem.

## Project Structure

```
ssh_explorer/
├── main.py                  # Application entry point
├── requirements.txt         # Python dependencies
├── src/
│   ├── gui/                # GUI components
│   │   ├── main_window.py  # Main application window
│   │   ├── file_pane.py    # File browser pane
│   │   └── ssh_dialog.py   # SSH connection dialog
│   └── core/               # Core functionality
│       ├── ssh_manager.py      # SSH/SFTP management
│       ├── file_operations.py  # File system operations
│       └── credentials.py      # Encrypted credential storage
├── config/                 # Configuration directory
│   └── connections.enc     # Encrypted saved connections (auto-created)
└── CLAUDE.md              # Developer documentation
```

## Security

- **Master Password**: Required to access saved connections
- **Encryption**: All saved credentials encrypted using Fernet (symmetric encryption)
- **Key Derivation**: Master password converted to encryption key using PBKDF2 with 100,000 iterations
- **No Plain Text**: Passwords never stored in plain text

**Important**: Remember your master password! There is no recovery mechanism if you forget it.

## Troubleshooting

### Connection Fails

- Verify the host is reachable (try `ping hostname`)
- Check username and password are correct
- Ensure SSH server is running on the remote host
- Check firewall settings allow SSH connections
- Verify the port number (default is 22)

### "Permission Denied" when browsing

- Some directories may require elevated permissions
- Try navigating to a directory you have access to
- On remote systems, ensure your SSH user has appropriate permissions

### Application won't start

- Ensure Python 3.8+ is installed: `python3 --version`
- Verify all dependencies are installed: `pip install -r requirements.txt`
- Check for error messages in the terminal

## License

MIT License - Feel free to use and modify as needed.

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## Acknowledgments

- Built with [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) for the GUI
- SSH functionality powered by [paramiko](https://www.paramiko.org/)
- Encryption using [cryptography](https://cryptography.io/)
