# Advanced File System with Compression

A web-based file system simulator built with Python Flask and a simple HTML/CSS/JavaScript frontend. The project lets users create folders and files, view file content, import/export files, save/load file system state, and apply compression algorithms such as Huffman and LZ4.

## Features

- Browser-based file manager interface
- Create, read, update, and delete files
- Create and navigate directories
- Import files from the local system
- Export selected files
- View file content as text, hex, and file information
- Apply compression manually or automatically
- Supported compression methods:
  - Huffman compression
  - LZ4-style compression
- Save and load complete file system state using `.fs` files
- Simple login page using browser local storage

## Tech Stack

- Python
- Flask
- Flask-CORS
- HTML
- CSS
- JavaScript

## Project Structure

```text
Advanced Compression/
+-- back.py
+-- login.html
+-- in.html
+-- sc.js
+-- st.css
+-- background-image.jpeg
+-- filesystem_backup.fs
+-- filesystem_backup (1).fs
```

## Requirements

Install Python 3.10 or newer. This project was tested with Python 3.12.

Required Python packages:

```bash
pip install flask flask-cors
```

## How to Run

1. Open the project folder in VS Code:

```text
D:\Advanced Compression
```

2. Open the VS Code terminal and install dependencies:

```bash
pip install flask flask-cors
```

3. Start the Flask backend:

```bash
python back.py
```

The backend will run at:

```text
http://127.0.0.1:5000
```

4. Open the frontend.

Recommended method:

- Install the **Live Server** extension in VS Code.
- Right-click `login.html`.
- Select **Open with Live Server**.

The frontend usually opens at a URL similar to:

```text
http://127.0.0.1:5500/login.html
```

## Login Details

Use any one of the following demo credentials:

| Username | Password |
|---|---|
| `admin` | `admin123` |
| `harsh` | `1234` |
| `ayush` | `7900` |

## Usage

After login, the main file system page allows you to:

- Navigate directories using the path bar
- Create new files and folders
- Select files or folders from the file browser
- Edit file content in the text viewer
- View hex output and file statistics
- Choose compression mode from the dropdown
- Apply or remove compression
- Save the virtual file system state
- Load a previously saved `.fs` file

## API Overview

The Flask backend exposes REST API endpoints under:

```text
http://localhost:5000/api
```

Important endpoints include:

- `GET /api/current_path`
- `GET /api/ls`
- `POST /api/cd`
- `POST /api/mkdir`
- `POST /api/create_file`
- `GET /api/read_file`
- `POST /api/write_file`
- `POST /api/delete`
- `POST /api/import_file`
- `GET /api/download_file`
- `POST /api/compress_file`
- `POST /api/decompress_file`
- `GET /api/file_info`
- `GET /api/save_fs_state`
- `POST /api/load_fs_state`

## Notes

- Keep the Flask terminal running while using the frontend.
- The login system is only for demonstration and uses hardcoded credentials in `login.html`.
- Flask debug mode is enabled for development.
- This project is not configured for production deployment.

## Future Improvements

- Add secure backend authentication
- Store users and files in a database
- Add unit tests for compression algorithms
- Serve frontend files directly from Flask
- Add drag-and-drop file upload
- Improve error handling and validation

## License

This project is for educational purposes. Add a license file if you plan to publish or reuse it publicly.
