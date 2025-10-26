# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SSH File Explorer is a cross-platform GUI application that provides a dual-pane file explorer interface for managing both local and remote filesystems via SSH. Built with Python and PyQt6, it allows users to browse, copy, and delete files between local and remote systems using drag-and-drop operations.

## Development Commands

### Setup
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate  # Linux/macOS
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

### Running
```bash
# Run the application
python main.py
```

## Architecture

The application follows a layered architecture:

1. **GUI Layer** (`src/gui/`) - PyQt6-based user interface components
2. **Core Layer** (`src/core/`) - Business logic and file operations
3. **Abstraction Layer** - Unified interface for local and remote filesystems

**Data Flow:**
- User interacts with FilePane widgets
- FilePanes use FileSystemInterface (LocalFileSystem or RemoteFileSystem)
- File transfers coordinated by FileTransferManager
- SSH connections managed by SSHConnection via paramiko
- Credentials encrypted/decrypted by CredentialManager using cryptography

**Key Design Patterns:**
- **Abstract Factory**: FileSystemInterface provides unified API for local/remote operations
- **Strategy Pattern**: Different file operation strategies for local vs remote
- **Observer Pattern**: Qt signals/slots for UI events and async operations

## Key Components

### GUI Components (`src/gui/`)
- **main_window.py**: Main application window with dual panes and toolbar
- **file_pane.py**: Individual file browser pane with tree view, path input, and drag-drop
- **ssh_dialog.py**: SSH connection dialog with saved connections management

### Core Components (`src/core/`)
- **ssh_manager.py**: SSH/SFTP connection handling via paramiko
- **file_operations.py**:
  - `FileSystemInterface`: Abstract interface for file operations
  - `LocalFileSystem`: Local filesystem implementation
  - `RemoteFileSystem`: Remote (SSH) filesystem implementation
  - `FileTransferManager`: Handles copying between filesystems
- **credentials.py**: Encrypted credential storage using Fernet encryption with PBKDF2 key derivation

### Configuration
- **config/connections.enc**: Encrypted saved SSH connections (created on first run)

## Important Patterns and Conventions

### File System Abstraction
Both `LocalFileSystem` and `RemoteFileSystem` implement the same `FileSystemInterface`, allowing FilePane to work with either transparently. When switching a pane to SSH mode, only the file_system instance is replaced.

### Drag and Drop
- Drag operation stores source paths in QMimeData as text
- Source FilePane reference stored as QMimeData property
- Drop event handled by destination pane, which delegates to MainWindow
- MainWindow coordinates transfer using FileTransferManager with appropriate SSH connection

### Security
- Master password required on first launch to create encryption key
- All saved credentials encrypted at rest using Fernet (symmetric encryption)
- Encryption key derived from master password using PBKDF2 with 100,000 iterations
- Salt stored with encrypted file (first 16 bytes)

### Thread Safety
File transfers run in background QThread (TransferThread) to prevent UI blocking. Progress updates via Qt signals.
