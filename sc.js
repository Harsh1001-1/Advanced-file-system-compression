document.addEventListener('DOMContentLoaded', () => {
    const API_BASE_URL = 'http://localhost:5000/api';

    // UI Elements
    const currentPathInput = document.getElementById('currentPathInput');
    const pathInput = document.getElementById('pathInput');
    const goBtn = document.getElementById('goBtn');
    const upBtn = document.getElementById('upBtn');
    const homeBtn = document.getElementById('homeBtn');
    const fileListUL = document.getElementById('fileList');
    const newFileBtn = document.getElementById('newFileBtn');
    const newDirBtn = document.getElementById('newDirBtn');
    const deleteBtn = document.getElementById('deleteBtn');
    const importFileInput = document.getElementById('importFile');
    const exportBtn = document.getElementById('exportBtn');
    const saveFsBtn = document.getElementById('saveFsBtn');
    const loadFsFileInput = document.getElementById('loadFsFile');
    const currentOpenFileNameSpan = document.getElementById('currentOpenFileName');

    const textContentArea = document.getElementById('textContentArea');
    const hexContentArea = document.getElementById('hexContentArea');
    const infoContentArea = document.getElementById('infoContentArea');
    const saveContentBtn = document.getElementById('saveContentBtn');
    const compressionSelect = document.getElementById('compressionSelect');
    const compressBtn = document.getElementById('compressBtn');
    const decompressBtn = document.getElementById('decompressBtn');
    const statusBar = document.getElementById('statusBar');

    const tabLinks = document.querySelectorAll('.tabs .tab-link');
    const tabContents = document.querySelectorAll('.tab-content');

    let currentOpenFilePath = null;
    let selectedItem = null; // { path: string, type: 'file' | 'directory', name: string }

    // --- Helper Functions ---
    async function apiRequest(endpoint, method = 'GET', body = null, isFileDownload = false) {
        const options = { method };
        if (body) {
            if (body instanceof FormData) {
                options.body = body;
            } else {
                options.headers = { 'Content-Type': 'application/json' };
                options.body = JSON.stringify(body);
            }
        }
        try {
            updateStatusBar('Processing...', false, true); // Indicate loading
            const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
            if (!response.ok) {
                let errorMsg = `HTTP error! status: ${response.status}`;
                try {
                    const errorData = await response.json();
                    errorMsg = errorData.error || errorData.message || errorMsg;
                } catch (e) { /* Failed to parse error JSON */ }
                throw new Error(errorMsg);
            }
            if (isFileDownload || response.headers.get("content-disposition")?.includes("attachment")) {
                return response.blob();
            }
            return await response.json();
        } catch (error) {
            console.error('API Request Error:', error);
            updateStatusBar(`Error: ${error.message}`, true);
            throw error;
        } finally {
            // Clear loading message if it was set by this request
            // This needs to be smarter if multiple requests can overlap
            if (statusBar.textContent === 'Processing...') {
                 updateStatusBar('Ready'); // Or last known status
            }
        }
    }

    function updateStatusBar(message, isError = false, isLoading = false) {
        statusBar.textContent = message;
        if (isLoading) statusBar.style.color = '#3498db'; // Blue for loading
        else statusBar.style.color = isError ? '#e74c3c' : '#2ecc71'; // Red for error, Green for success
    }

    function formatSize(sizeBytes) {
        if (sizeBytes === undefined || sizeBytes === null) return 'N/A';
        if (sizeBytes < 1024) return `${sizeBytes} B`;
        if (sizeBytes < 1024 ** 2) return `${(sizeBytes / 1024).toFixed(1)} KB`;
        if (sizeBytes < 1024 ** 3) return `${(sizeBytes / 1024 ** 2).toFixed(1)} MB`;
        return `${(sizeBytes / 1024 ** 3).toFixed(1)} GB`;
    }

    function clearContentViews() {
        textContentArea.value = '';
        hexContentArea.textContent = '[Hex view]';
        infoContentArea.textContent = '[File info]';
        currentOpenFileNameSpan.textContent = '';
        currentOpenFilePath = null;
    }

    // --- Core Logic ---
    async function refreshFileList() {
        try {
            // List current directory; backend's /api/ls now defaults to current
            const data = await apiRequest(`/ls`);
            fileListUL.innerHTML = '';
            const dirs = data.filter(item => item.type === 'directory').sort((a,b) => a.name.localeCompare(b.name));
            const files = data.filter(item => item.type === 'file').sort((a,b) => a.name.localeCompare(b.name));

            [...dirs, ...files].forEach(item => {
                const li = document.createElement('li');
                const nameSpan = document.createElement('span');
                nameSpan.textContent = item.name;
                nameSpan.className = 'item-name';
                li.appendChild(nameSpan);

                const detailsSpan = document.createElement('span');
                detailsSpan.className = 'file-details';

                li.dataset.name = item.name;
                li.dataset.type = item.type;
                // The 'path' from backend for 'ls' is now absolute-like (e.g. /foo/bar.txt or /dir)
                // For operations, we often just need the name relative to current dir, or the full path.
                // Let's store the name and type, and rely on currentOpenFilePath for operations.
                // For selection, we'll use the name and type.
                // Path from backend is full path from root, e.g. /folder/file.txt
                li.dataset.fullpath = item.path;


                let iconClass = 'file-icon';
                if (item.type === 'directory') iconClass = 'dir-icon';
                else if (item.name.endsWith('.pdf')) iconClass = 'file-icon-pdf';
                else if (item.name.endsWith('.doc') || item.name.endsWith('.docx')) iconClass = 'file-icon-doc';
                else if (item.name.endsWith('.mp3')) iconClass = 'file-icon-mp3';
                else if (item.name.endsWith('.txt')) iconClass = 'file-icon-txt';
   
                li.classList.add(iconClass);

                let detailsText = '';
                if (item.type === 'file') {
                    detailsText += `${formatSize(item.size)}`;
                    if (item.compression) {
                        detailsText += `, ${item.compression}`;
                         if (item.size > 0 && item.original_size > 0) {
                            const ratio = item.original_size / item.size;
                            detailsText += ` (${ratio.toFixed(1)}x)`;
                        }
                    }
                }
                detailsSpan.textContent = detailsText;
                li.appendChild(detailsSpan);

                li.addEventListener('click', (e) => {
                    e.stopPropagation(); // Prevent event bubbling if not needed
                    selectedItem = { name: item.name, type: item.type, path: item.path }; // Use full path for selection context
                    document.querySelectorAll('#fileList li').forEach(el => el.classList.remove('selected'));
                    li.classList.add('selected');
                    updateStatusBar(`Selected: ${item.name}`);
                });
                li.addEventListener('dblclick', () => handleItemDoubleClick(item.name, item.type, item.path));
                fileListUL.appendChild(li);
            });
            await updateCurrentPathDisplay();
            updateStatusBar('File list refreshed.');
        } catch (error) { /* Handled by apiRequest */ }
    }

    async function updateCurrentPathDisplay() {
        try {
            const data = await apiRequest('/current_path');
            currentPathInput.value = data.path;
        } catch (error) { /* ... */ }
    }

    async function handleItemDoubleClick(itemName, itemType, itemFullPath) {
        if (itemType === 'directory') {
            try {
                // CD uses paths relative to current or absolute from root.
                // Backend's item.path for 'ls' is absolute-like from root.
                await apiRequest('/cd', 'POST', { path: itemFullPath });
                pathInput.value = '';
                selectedItem = null; // Clear selection after CD
                clearContentViews();
                refreshFileList();
            } catch (error) { /* ... */ }
        } else if (itemType === 'file') {
            openFile(itemFullPath); // Open using the full path
        }
    }

    async function openFile(filePath) { // filePath is absolute-like from VFS root
        clearContentViews();
        try {
            const data = await apiRequest(`/read_file?path=${encodeURIComponent(filePath)}`);
            currentOpenFilePath = filePath;
            currentOpenFileNameSpan.textContent = `- ${filePath.split('/').pop()}`;

            if (data.is_text) {
                textContentArea.value = data.content;
            } else {
                textContentArea.value = `[Binary Content - Not displayed as text]\nView in Hex tab or download.`;
            }

            // Fetch raw bytes for hex view
            const blob = await apiRequest(`/download_file?path=${encodeURIComponent(filePath)}`, 'GET', null, true);
            const arrayBuffer = await blob.arrayBuffer();
            displayHexView(arrayBuffer);

            // Fetch and display info
            const infoData = await apiRequest(`/file_info?path=${encodeURIComponent(filePath)}`);
            displayInfoView(infoData.stats, infoData.compression_stats);

            compressionSelect.value = data.compression || 'none';
            updateStatusBar(`Opened: ${filePath}`);
            activateTab('textView');
        } catch (error) {
            updateStatusBar(`Error opening ${filePath}: ${error.message}`, true);
            clearContentViews(); // Clear on error
        }
    }

    function displayHexView(arrayBuffer) {
        const bytes = new Uint8Array(arrayBuffer);
        let hexString = '';
        if (bytes.length === 0) {
            hexContentArea.textContent = "[Empty File]";
            return;
        }
        for (let i = 0; i < bytes.length; i += 16) {
            const chunk = bytes.slice(i, i + 16);
            const offset = i.toString(16).padStart(8, '0');
            const hexBytes = Array.from(chunk).map(b => b.toString(16).padStart(2, '0')).join(' ');
            const asciiChars = Array.from(chunk).map(b => (b >= 32 && b <= 126) ? String.fromCharCode(b) : '.').join('');
            hexString += `${offset}: ${hexBytes.padEnd(16 * 3 - 1)} |${asciiChars.padEnd(16)}|\n`;
        }
        hexContentArea.textContent = hexString;
    }

    function displayInfoView(stats, compressionStats) {
        if (!stats) {
            infoContentArea.textContent = "[No file info available]";
            return;
        }
        let infoText = `File Name: ${stats.name}\n`;
        infoText += `Full Path: ${stats.path}\n`;
        infoText += `Created: ${stats.created}\n`;
        infoText += `Modified: ${stats.modified}\n`;
        infoText += `Original Size: ${formatSize(stats.original_size)}\n`;
        infoText += `Current Size: ${formatSize(stats.compressed_size)}\n`;

        if (stats.compression) {
            infoText += `Compression: ${stats.compression}\n`;
            if (compressionStats && compressionStats.original_size > 0 && compressionStats.compressed_size > 0) {
                 infoText += `Compression Ratio: ${compressionStats.ratio.toFixed(2)}x\n`;
                 infoText += `Space Saved: ${formatSize(compressionStats.space_saved)}\n`;
                 infoText += `Percent Saved: ${compressionStats.percent_saved.toFixed(1)}%\n`;
            }
        } else {
            infoText += "Compression: None\n";
        }
        infoContentArea.textContent = infoText;
    }

    // --- Event Listeners ---
    goBtn.addEventListener('click', async () => {
        const targetPath = pathInput.value.trim();
        if (targetPath) {
            try {
                await apiRequest('/cd', 'POST', { path: targetPath });
                pathInput.value = '';
                selectedItem = null;
                clearContentViews();
                refreshFileList();
            } catch (error) { /* ... */ }
        }
    });

    upBtn.addEventListener('click', async () => {
        try {
            await apiRequest('/cd', 'POST', { path: '..' });
            selectedItem = null;
            clearContentViews();
            refreshFileList();
        } catch (error) { /* ... */ }
    });

    homeBtn.addEventListener('click', async () => {
        try {
            await apiRequest('/cd', 'POST', { path: '/' });
            selectedItem = null;
            clearContentViews();
            refreshFileList();
        } catch (error) { /* ... */ }
    });

    newFileBtn.addEventListener('click', async () => {
        const fileName = prompt("Enter new file name (e.g., newfile.txt):");
        if (fileName && fileName.trim()) {
            try {
                // Path for create_file is relative to current dir, or absolute
                await apiRequest('/create_file', 'POST', { path: fileName.trim() });
                refreshFileList();
                // Optionally open this new file
                // To get full path of new file: join currentPathInput.value with fileName
                // This needs careful handling of path joining logic.
                // For now, just refresh. User can double click.
                updateStatusBar(`File created: ${fileName.trim()}`);
            } catch (error) { /* ... */ }
        }
    });

    newDirBtn.addEventListener('click', async () => {
        const dirName = prompt("Enter new directory name:");
        if (dirName && dirName.trim()) {
            try {
                await apiRequest('/mkdir', 'POST', { path: dirName.trim() });
                refreshFileList();
                updateStatusBar(`Directory created: ${dirName.trim()}`);
            } catch (error) { /* ... */ }
        }
    });

    deleteBtn.addEventListener('click', async () => {
        if (!selectedItem) {
            alert("Please select a file or directory to delete.");
            return;
        }
        if (confirm(`Are you sure you want to delete "${selectedItem.name}"?`)) {
            try {
                // Delete uses the full path of the selected item
                await apiRequest('/delete', 'POST', { path: selectedItem.path });
                if (currentOpenFilePath === selectedItem.path) {
                    clearContentViews();
                }
                selectedItem = null;
                refreshFileList();
                updateStatusBar(`Deleted: ${selectedItem?.name || 'item'}`); // selectedItem is null now
            } catch (error) { /* ... */ }
        }
    });

    importFileInput.addEventListener('change', async (event) => {
        const file = event.target.files[0];
        if (file) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                const result = await apiRequest('/import_file', 'POST', formData);
                refreshFileList();
                updateStatusBar(`Imported: ${result.filename}`);
            } catch (error) { /* ... */ }
            importFileInput.value = ''; // Reset file input
        }
    });

    exportBtn.addEventListener('click', async () => {
        if (!selectedItem || selectedItem.type !== 'file') {
            alert("Please select a file to export.");
            return;
        }
        try {
            const blob = await apiRequest(`/download_file?path=${encodeURIComponent(selectedItem.path)}`, 'GET', null, true);
            const link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = selectedItem.name;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            URL.revokeObjectURL(link.href);
            updateStatusBar(`Exported ${selectedItem.name}.`);
        } catch (error) { /* ... */ }
    });

    saveContentBtn.addEventListener('click', async () => {
        if (!currentOpenFilePath) {
            alert("No file is open to save.");
            return;
        }
        const content = textContentArea.value;
        const compression = compressionSelect.value;
        try {
            await apiRequest('/write_file', 'POST', {
                path: currentOpenFilePath,
                content: content,
                compression: compression
            });
            updateStatusBar(`Saved: ${currentOpenFilePath.split('/').pop()}`);
            openFile(currentOpenFilePath); // Re-open to refresh stats
            refreshFileList(); // Update list view (size, compression type)
        } catch (error) { /* ... */ }
    });

    compressBtn.addEventListener('click', async () => {
        if (!currentOpenFilePath) {
            alert("No file is open to compress.");
            return;
        }
        const compressionType = compressionSelect.value;
        if (compressionType === 'none') { // "auto" is also a valid type for the backend endpoint now
            alert("Please select a compression method (Auto, Huffman, or LZ4).");
            return;
        }
        try {
            await apiRequest('/compress_file', 'POST', {
                path: currentOpenFilePath,
                compression_type: compressionType
            });
            updateStatusBar(`Applied compression to ${currentOpenFilePath.split('/').pop()}`);
            openFile(currentOpenFilePath);
            refreshFileList();
        } catch (error) { /* ... */ }
    });

    decompressBtn.addEventListener('click', async () => {
         if (!currentOpenFilePath) {
            alert("No file is open to decompress.");
            return;
        }
        try {
            const result = await apiRequest('/decompress_file', 'POST', { path: currentOpenFilePath });
            if (result.success === false && result.message) {
                 updateStatusBar(result.message, true);
            } else {
                updateStatusBar(`Decompressed ${currentOpenFilePath.split('/').pop()}`);
            }
            openFile(currentOpenFilePath);
            refreshFileList();
        } catch (error) { /* ... */ }
    });

    tabLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            activateTab(e.currentTarget.dataset.tab);
        });
    });

    function activateTab(tabId) {
        tabLinks.forEach(l => l.classList.remove('active'));
        tabContents.forEach(c => c.classList.remove('active'));
        document.querySelector(`.tabs .tab-link[data-tab="${tabId}"]`).classList.add('active');
        document.getElementById(tabId).classList.add('active');
    }

    saveFsBtn.addEventListener('click', async () => {
        try {
            const blob = await apiRequest('/save_fs_state', 'GET', null, true);
            const link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = 'filesystem_backup.fs';
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            URL.revokeObjectURL(link.href);
            updateStatusBar('File system state saved for download.');
        } catch (error) { /* ... */ }
    });

    loadFsFileInput.addEventListener('change', async (event) => {
        const file = event.target.files[0];
        if (file) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                await apiRequest('/load_fs_state', 'POST', formData);
                selectedItem = null;
                clearContentViews();
                refreshFileList(); // Refresh with the root of the loaded FS
                updateStatusBar('File system state loaded.');
            } catch (error) { /* ... */ }
            loadFsFileInput.value = '';
        }
    });

    // Initial Load
    refreshFileList();
    activateTab('textView');
});
 if (localStorage.getItem('loggedIn') !== 'true') {
    window.location.href = 'login.html';
  }
  function logout() {
  localStorage.removeItem('loggedIn');
  window.location.href = 'login.html';
}