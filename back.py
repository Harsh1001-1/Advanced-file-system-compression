import os
import json
import shutil
import pickle
from datetime import datetime
from typing import Dict, List, Union, Any, Tuple
import heapq
from collections import Counter
import io

from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS 

# ===== Harsh chauhan: Core File System Structure =====
# Global user-specific file systems

class FileNode:
    """Base class for all items in the file system"""
    def __init__(self, name: str, parent=None):
        self.name = name
        self.parent = parent
        self.created_time = datetime.now()
        self.modified_time = self.created_time

    def get_path(self) -> str:
        """Get the absolute path of the node"""
        if self.parent is None: 
            return self.name 
        if self.parent.name == "root" and self.parent.parent is None: 
             return os.path.join("/", self.name)
        return os.path.join(self.parent.get_path(), self.name)


    def update_modified_time(self):
        """Update the last modified time"""
        self.modified_time = datetime.now()

class FileItem(FileNode):
    """Represents a file in the file system"""
    def __init__(self, name: str, parent=None, content=None, compression=None):
        super().__init__(name, parent)
        self.content = content or b''
        self.compression = compression  
        self.original_size = len(self.content)
        self.compressed_size = self.original_size
        self.huffman_metadata = None

    def get_stats(self) -> Dict:
        """Get statistics about the file"""
        cs = self.compressed_size if self.compressed_size is not None else 0
        os_ = self.original_size if self.original_size is not None else 0
        ratio = os_ / cs if cs > 0 else 1.0

        return {
            'name': self.name,
            'path': self.get_path(),
            'created': self.created_time,
            'modified': self.modified_time,
            'compression': self.compression,
            'original_size': os_,
            'compressed_size': cs,
            'compression_ratio': ratio
        }

    def set_content(self, content, compression=None):
        """Set file content with optional compression"""
        self.update_modified_time()
        self.content = content
        self.original_size = len(content)
        self.compression = compression
        self.huffman_metadata = None 

class Directory(FileNode):
    """Represents a directory in the file system"""
    def __init__(self, name: str, parent=None):
        super().__init__(name, parent)
        self.children: Dict[str, Union[FileItem, 'Directory']] = {}

    def add_child(self, node: Union[FileItem, 'Directory']):
        """Add a child node (file or directory) to this directory"""
        self.update_modified_time()
        node.parent = self
        self.children[node.name] = node
        return node

    def remove_child(self, name: str) -> bool:
        """Remove a child node by name"""
        if name in self.children:
            self.update_modified_time()
            del self.children[name]
            return True
        return False

    def get_child(self, name: str) -> Union[FileItem, 'Directory', None]:
        """Get a child node by name"""
        return self.children.get(name)

    def list_children(self) -> List[str]:
        """List all child node names"""
        return list(self.children.keys())

    def get_node_by_path(self, path: str) -> Union[FileItem, 'Directory', None]:
        """Get a node by relative path from this directory"""
        if not path or path == '.':
            return self

        if path == '..':
            return self.parent if self.parent else self 

        parts = path.replace('\\', '/').strip('/').split('/')
        current_node = self

        for part in parts:
            if not part: continue 
            if part == '.': continue
            if part == '..':
                current_node = current_node.parent if current_node.parent else current_node
                continue

            if isinstance(current_node, Directory) and part in current_node.children:
                current_node = current_node.children[part]
            else:
                return None 
        return current_node


class FileSystem:
    """Main file system class that manages the directory structure"""
    def __init__(self):
        self.root = Directory("root") 
        self.current_directory = self.root
        self.compression_manager = None  

    def set_compression_manager(self, manager):
        """Set the compression manager for this file system"""
        self.compression_manager = manager

    def get_current_path(self) -> str:
        """Get the current directory path, displayed nicely for UI"""
        if self.current_directory == self.root:
            return "/" 
        path = self.current_directory.get_path()
        if path.startswith("root/"):
             path = path[len("root"):] 
        elif path == "root":
             path = "/"
        return path if path.startswith("/") else "/" + path


    def _resolve_path_to_parent_and_name(self, path: str) -> Tuple[Union[Directory, None], str]:
        """Helper to resolve a path to its parent Directory and the final component name."""
        path = path.replace('\\', '/').strip('/')
        if not path: 
            return None, ""

        if '/' not in path: 
            return self.current_directory, path

        if path.startswith('/'):
            parent_dir_path_str = os.path.dirname(path)
            name = os.path.basename(path)
            parent_node = self.root.get_node_by_path(parent_dir_path_str.strip('/')) if parent_dir_path_str else self.root
        else: 
            parent_dir_path_str = os.path.dirname(path)
            name = os.path.basename(path)
            parent_node = self.current_directory.get_node_by_path(parent_dir_path_str) if parent_dir_path_str else self.current_directory

        if isinstance(parent_node, Directory):
            return parent_node, name
        return None, name


    def change_directory(self, path: str) -> bool:
        """Change current directory. Handles absolute and relative paths."""
        path = path.replace('\\', '/').strip()
        target_node = None

        if not path :
            self.current_directory = self.root
            return True
        if path == "/":
            self.current_directory = self.root
            return True

        if path.startswith('/'):
            target_node = self.root.get_node_by_path(path.lstrip('/'))
        else:
            target_node = self.current_directory.get_node_by_path(path)

        if target_node and isinstance(target_node, Directory):
            self.current_directory = target_node
            return True
        return False


    def make_directory(self, path: str) -> bool:
        """Create a new directory"""
        parent, name = self._resolve_path_to_parent_and_name(path)
        if not name or not parent or name in parent.children:
            return False
        parent.add_child(Directory(name))
        return True

    def create_file(self, path: str, content=b'', compression=None) -> bool:
        """Create a new file with optional content and compression"""
        parent, name = self._resolve_path_to_parent_and_name(path)
        if not name or not parent or name in parent.children:
            return False

        file_item = FileItem(name, parent, content)
        parent.add_child(file_item)

        if compression and self.compression_manager:
            self.compression_manager.compress_file(file_item, compression)
        elif self.compression_manager: 
            file_item.original_size = len(content)
            file_item.compressed_size = len(content)

        return True

    def get_file(self, path: str) -> Union[FileItem, None]:
        """Get a file by path (can be absolute or relative)"""
        path_str = path.replace('\\', '/').strip()
        node = None
        if path_str.startswith('/'):
            node = self.root.get_node_by_path(path_str.lstrip('/'))
        else:
            node = self.current_directory.get_node_by_path(path_str)

        if node and isinstance(node, FileItem):
            return node
        return None

    def read_file(self, path: str) -> bytes:
        """Read a file's content, decompressing if necessary"""
        file_item = self.get_file(path)
        if not file_item:
            raise FileNotFoundError(f"File not found: {path}")

        if file_item.compression and self.compression_manager:
            return self.compression_manager.decompress_file(file_item)
        return file_item.content

    def write_file(self, path: str, content: bytes, compression=None) -> bool:
        """Write content to a file, with optional compression"""
        file_item = self.get_file(path)

        if not file_item:
            return self.create_file(path, content, compression)

        # Update existing file
        file_item.set_content(content) 

        if compression and self.compression_manager:
            self.compression_manager.compress_file(file_item, compression)
        elif file_item.compression and self.compression_manager: 
            self.compression_manager.compress_file(file_item, file_item.compression)
        else:
            file_item.compressed_size = len(content)
            file_item.compression = None
            file_item.huffman_metadata = None
        return True

    def delete(self, path: str) -> bool:
        """Delete a file or directory"""
        parent, name = self._resolve_path_to_parent_and_name(path)
        if not parent or not name or name not in parent.children:
            return False
        return parent.remove_child(name)

    def list_directory(self, dir_path_str: str = '') -> List[Dict]:
        """List contents of a directory (specified by path relative to FS root, or current if empty) with details"""
        directory_to_list = self.current_directory
        if dir_path_str:
            resolved_dir = self.root.get_node_by_path(dir_path_str.strip('/'))
            if resolved_dir and isinstance(resolved_dir, Directory):
                directory_to_list = resolved_dir
            else:
                return []

        result = []
        for name, node in directory_to_list.children.items():
            node_path = node.get_path()
            if isinstance(node, FileItem):
                stats = node.get_stats()
                result.append({
                    'name': name,
                    'path': node_path, 
                    'type': 'file',
                    'created': stats['created'].strftime('%Y-%m-%d %H:%M:%S'),
                    'modified': stats['modified'].strftime('%Y-%m-%d %H:%M:%S'),
                    'compression': stats['compression'],
                    'size': stats['compressed_size'],
                    'original_size': stats['original_size']
                })
            elif isinstance(node, Directory):
                result.append({
                    'name': name,
                    'path': node_path, 
                    'type': 'directory',
                    'created': node.created_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'modified': node.modified_time.strftime('%Y-%m-%d %H:%M:%S')
                })
        return result

    def save_to_disk(self, file_handle) -> bool:
        """Save the file system structure to an open file handle"""
        try:
            pickle.dump(self, file_handle)
            return True
        except Exception as e:
            print(f"Error saving file system: {e}")
            return False

    @staticmethod
    def load_from_disk(file_handle) -> 'FileSystem':
        """Load a file system from an open file handle"""
        try:
            return pickle.load(file_handle)
        except Exception as e:
            print(f"Error loading file system: {e}")
            raise 


# ===== Ayush Dhiman: Huffman Compression =====

import heapq
from collections import Counter
from typing import Dict, List, Tuple, Any
class HuffmanNode:
    """Node class for Huffman tree construction"""
    
    def __init__(self, char, freq):
        self.char = char 
        self.freq = freq  
        self.left = None  
        self.right = None 
        
    def __lt__(self, other):
      
        return self.freq < other.freq
    
    def __eq__(self, other):
        if other is None:
            return False
        return self.freq == other.freq

class HuffmanCompression:
    """Implementation of Huffman coding compression algorithm"""
    
    def __init__(self):
        self.codes = {}
        self.reverse_mapping = {}
        
    def _build_huffman_tree(self, text: bytes) -> HuffmanNode:
        """Build Huffman tree from input data"""
       
        frequency = Counter(text)
        
        # Create a priority queue (min heap)
        priority_queue = [HuffmanNode(char, freq) for char, freq in frequency.items()]
        heapq.heapify(priority_queue)
        
        # Build the Huffman tree
        while len(priority_queue) > 1:
            # Get two nodes with the lowest frequency
            left = heapq.heappop(priority_queue)
            right = heapq.heappop(priority_queue)
            internal = HuffmanNode(None, left.freq + right.freq)
            internal.left = left
            internal.right = right
            
            heapq.heappush(priority_queue, internal)
        return priority_queue[0] if priority_queue else None
    
    def _make_codes_helper(self, node: HuffmanNode, current_code: str):
        """Recursively generate Huffman codes"""
        if node is None:
            return
            
        if node.char is not None:
            self.codes[node.char] = current_code
            self.reverse_mapping[current_code] = node.char
            return
        self._make_codes_helper(node.left, current_code + '0')
        self._make_codes_helper(node.right, current_code + '1')
        
    def _make_codes(self, root: HuffmanNode):
        """Generate Huffman codes for each byte in the tree"""
        self.codes = {}
        self.reverse_mapping = {}
        
        self._make_codes_helper(root, '')
    
    def compress(self, data: bytes) -> tuple:
        """Compress the input data using Huffman coding"""
        if not data:
            return b'', {'tree': {}, 'padding': 0}
        root = self._build_huffman_tree(data)
        
        # Generate codes
        self._make_codes(root)
        
        # Convert data to encoded bits
        encoded_text = ''
        for byte in data:
            if byte in self.codes:
                encoded_text += self.codes[byte]
        padding = 8 - (len(encoded_text) % 8) if len(encoded_text) % 8 != 0 else 0
        encoded_text += '0' * padding
        result = bytearray()
        chunk_size = 10000  
        for i in range(0, len(encoded_text), chunk_size):
            chunk = encoded_text[i:i+chunk_size]
            # Make sure chunk length is multiple of 8
            remainder = len(chunk) % 8
            if remainder > 0 and i + chunk_size < len(encoded_text):
                chunk = chunk[:-remainder]

            for j in range(0, len(chunk), 8):
                if j + 8 <= len(chunk):
                    byte = chunk[j:j+8]
                    try:
                        result.append(int(byte, 2))
                    except ValueError:
                        result.append(0)
            
        # Save metadata needed for decompression
        metadata = {
            'tree': self.codes,
            'padding': padding
        }
        
        return bytes(result), metadata
    
    def decompress(self, data: bytes, metadata: dict) -> bytes:
        """Decompress data using provided metadata"""
        codes = metadata['tree']
        padding = metadata['padding']
        
        # Protection against empty or corrupted metadata
        if not codes:
            return data
        
        # Rebuild reverse mapping
        self.reverse_mapping = {code: char for char, code in codes.items()}
        
        # Convert bytes to binary string
        binary_str = ''
        for byte in data:
            binary_str += format(byte, '08b')
            
        # Remove padding
        if padding > 0 and len(binary_str) >= padding:
            binary_str = binary_str[:-padding]
            
        # Decode the text
        result = bytearray()
        current_code = ''
        
        for bit in binary_str:
            current_code += bit
            if current_code in self.reverse_mapping:
                result.append(self.reverse_mapping[current_code])
                current_code = ''
                
        return bytes(result)

# ===== Rishabh Jain: LZ4 Compression =====
class LZ4Compression:
    """Implementation of a simplified LZ4-like compression algorithm"""
    
    def __init__(self):
        self.window_size = 4096  # Default window size
        self.min_match_length = 4  # Minimum match length
        
    def _find_match(self, data: bytes, current_pos: int) -> tuple:
        """Find the longest match of the current position in the window"""
        start = max(0, current_pos - self.window_size)
        window = data[start:current_pos]
        
        best_length = 0
        best_offset = 0
        
        # Try different match lengths
        for match_len in range(self.min_match_length, 255 + self.min_match_length):
            if current_pos + match_len > len(data):
                break
                
            # Limit the pattern size to avoid buffer issues
            pattern_size = min(match_len, 255)  # Cap at 255 to prevent overflow
            to_match = data[current_pos:current_pos + pattern_size]
            pos = window.find(to_match)
            if pos != -1:
                offset = current_pos - start - pos
                if pattern_size > best_length:
                    best_length = pattern_size
                    best_offset = offset
            else:
                break
                
        return best_offset, best_length
    
    def compress(self, data: bytes) -> bytes:
        """Compress data using a simplified LZ4-like algorithm"""
        if not data:
            return b''
            
        result = bytearray()
        pos = 0
        
        while pos < len(data):
            # Find a match in the window
            offset, match_len = self._find_match(data, pos)
            
            if match_len >= self.min_match_length:
                # Ensure offset fits in 15 bits (0-32767)
                if offset > 0x7FFF:
                    token = 0  # 0 in the most significant bit (literal)
                    result.append(token | 1)  # encode one literal
                    result.append(data[pos])
                    pos += 1
                    continue
                token = 1 << 7  # 1 in the most significant bit
                result.append(token | ((offset >> 8) & 0x7F))  # High 7 bits of offset
                result.append(offset & 0xFF)
                encoded_len = min(match_len, 255)
                result.append(encoded_len)  # Length
                pos += encoded_len
            else:
                start = pos
                literal_count = 0
                
                while pos < len(data) and literal_count < 127:
                    next_offset, next_match_len = self._find_match(data, pos + 1) if pos + 1 < len(data) else (0, 0)
                    if next_match_len >= self.min_match_length or literal_count >= 127:
                        break
                    pos += 1
                    literal_count += 1

                literal_length = max(1, literal_count + 1)
                literal_length = min(literal_length, 127)  # Ensure we don't exceed 7 bits
                
                result.append(literal_length & 0x7F)
                end_pos = min(start + literal_length, len(data))
                result.extend(data[start:end_pos])
                if start == pos and pos < len(data):
                    pos += 1
                else:
                    pos = end_pos
                
        return bytes(result)
    
    def decompress(self, data: bytes) -> bytes:
        """Decompress data compressed with our simplified LZ4-like algorithm"""
        if not data:
            return b''
            
        result = bytearray()
        pos = 0
        
        while pos < len(data):
            if pos >= len(data):
                break

            token = data[pos]
            pos += 1
            
            if token & 0x80:  # Check if the most significant bit is 1 (match)
                if pos + 1 >= len(data):
                    break  # Not enough data for a match
                
                # Extract offset
                offset = ((token & 0x7F) << 8) | data[pos]
                pos += 1
                
                # Extract length
                if pos >= len(data):
                    break  # Not enough data for length
                
                length = data[pos]
                pos += 1
                
                # Skip invalid offsets
                if offset == 0 or offset > len(result):
                    continue
                
                # Copy from the already decompressed data
                for i in range(length):
                    if offset <= len(result):
                        result.append(result[-offset])
                    else:
                        break  # Protection against invalid offsets
            else:
                length = token & 0x7F
                
                # Ensure we have enough data
                if pos + length > len(data):
                    # Just copy what we have and stop
                    result.extend(data[pos:])
                    break
                
                # Copy the literal data
                result.extend(data[pos:pos+length])
                pos += length
                
        return bytes(result)


# ===== Compression Manager =====
class CompressionManager:
    """Manages compression and decompression of files"""
    
    def __init__(self):
        self.huffman = HuffmanCompression()
        self.lz4 = LZ4Compression()
        self.metadata_store = {}  # Stores metadata for decompression
        
    def _is_text_file(self, data: bytes) -> bool:
        """Determine if a file is likely to be a text file"""
        if not data:
            return True

        if len(data) > 10000:
            sample = data[:5000] + data[-5000:]
        else:
            sample = data
        printable_count = sum(1 for byte in sample if 32 <= byte <= 126 or byte in (9, 10, 13))
        return printable_count / len(sample) > 0.8
        
    def compress_file(self, file_item: FileItem, compression_type=None) -> None:
        """Compress a file using the specified or auto-selected algorithm"""
        data = file_item.content
        if not data:
            file_item.original_size = 0
            file_item.compressed_size = 0
            file_item.compression = compression_type
            return

        if len(data) > 50 * 1024 * 1024:  # 50 MB
            if compression_type == 'huffman':
                print(f"Warning: {file_item.name} is very large for Huffman compression. Consider using LZ4.")
        
        # Determine file type if compression type is not specified
        if compression_type is None:
            is_text = self._is_text_file(data)
            compression_type = 'huffman' if is_text else 'lz4'
            
        # Store original size
        file_item.original_size = len(data)
        
        try:
            # Apply compression
            if compression_type == 'huffman':
                compressed_data, metadata = self.huffman.compress(data)
                self.metadata_store[file_item.get_path()] = metadata
            elif compression_type == 'lz4':
                compressed_data = self.lz4.compress(data)
                self.metadata_store[file_item.get_path()] = None  # No special metadata for LZ4
            else:
                # No compression
                compressed_data = data
                compression_type = None
                
            # Update file item
            file_item.content = compressed_data
            file_item.compression = compression_type
            file_item.compressed_size = len(compressed_data)
            
        except Exception as e:
            print(f"Compression error for {file_item.name}: {str(e)}")
            # If compression fails, keep the file uncompressed
            file_item.content = data
            file_item.compression = None
            file_item.compressed_size = len(data)
        
    def decompress_file(self, file_item: FileItem) -> bytes:
        """Decompress a file based on its compression type"""
        if not file_item.compression:
            return file_item.content
            
        data = file_item.content
        
        try:
            if file_item.compression == 'huffman':
                metadata = self.metadata_store.get(file_item.get_path())
                if metadata:
                    return self.huffman.decompress(data, metadata)
                else:
                    print(f"Warning: Missing metadata for Huffman decompression of {file_item.get_path()}")
                    return data
                    
            elif file_item.compression == 'lz4':
                return self.lz4.decompress(data)
        except Exception as e:
            print(f"Decompression error for {file_item.name}: {str(e)}")
            
        return data
    def get_compression_stats(self, file_item: FileItem) -> Dict:
        """Get compression statistics for a file"""
        if not file_item.compression:
            return {
                'compression': None,
                'original_size': file_item.original_size,
                'compressed_size': file_item.original_size,
                'ratio': 1.0
            }
            
        ratio = file_item.original_size / file_item.compressed_size if file_item.compressed_size > 0 else 1.0
        
        return {
            'compression': file_item.compression,
            'original_size': file_item.original_size,
            'compressed_size': file_item.compressed_size,
            'ratio': ratio,
            'space_saved': file_item.original_size - file_item.compressed_size,
            'percent_saved': (1 - (file_item.compressed_size / file_item.original_size)) * 100 if file_item.original_size > 0 else 0
        }

# ===== Flask App Setup =====
app = Flask(__name__)
CORS(app)

fs = FileSystem()
compression_manager = CompressionManager()
fs.set_compression_manager(compression_manager)

# --- API Endpoints ---
@app.route('/api/current_path', methods=['GET'])
def get_current_path_api():
    return jsonify({'path': fs.get_current_path()})

@app.route('/api/ls', methods=['GET'])
def list_directory_api():
    path_to_list_from_root = request.args.get('path', '').strip('/')
    if not path_to_list_from_root: # List current directory
        target_dir_node = fs.current_directory
        path_param_for_fs_list = target_dir_node.get_path().replace(fs.root.name + os.sep, '', 1).strip('/') if target_dir_node != fs.root else ''
        items = fs.list_directory(path_param_for_fs_list)
    else:
        items = fs.list_directory(path_to_list_from_root)
    return jsonify(items)


@app.route('/api/cd', methods=['POST'])
def change_directory_api():
    data = request.get_json()
    path = data.get('path')
    if fs.change_directory(path):
        return jsonify({'success': True, 'new_path': fs.get_current_path()})
    return jsonify({'success': False, 'error': 'Path not found or not a directory'}), 404

@app.route('/api/mkdir', methods=['POST'])
def make_directory_api():
    data = request.get_json()
    path = data.get('path')
    if not path: return jsonify({'success': False, 'error': 'Path is required'}), 400
    if fs.make_directory(path):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Could not create directory (already exists or invalid path?)'}), 400

@app.route('/api/create_file', methods=['POST'])
def create_file_api():
    data = request.get_json()
    path = data.get('path')
    if not path: return jsonify({'success': False, 'error': 'Path is required'}), 400
    if fs.create_file(path, content=b''):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Could not create file (already exists or invalid path?)'}), 400

@app.route('/api/read_file', methods=['GET'])
def read_file_api():
    path = request.args.get('path')
    if not path: return jsonify({'error': 'Path parameter is required'}), 400
    try:
        file_item = fs.get_file(path)
        if not file_item: raise FileNotFoundError()

        content_bytes = fs.read_file(path) # Already decompressed
        is_text = compression_manager._is_text_file(content_bytes)
        content_str = ""
        if is_text:
            try:
                content_str = content_bytes.decode('utf-8')
            except UnicodeDecodeError:
                is_text = False # Fallback if decoding fails despite heuristic

        return jsonify({
            'path': path,
            'content': content_str if is_text else "[Binary Content]",
            'is_text': is_text,
            'compression': file_item.compression,
            'original_size': file_item.original_size,
            'compressed_size': file_item.compressed_size
        })
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download_file', methods=['GET'])
def download_file_api():
    path = request.args.get('path')
    if not path: return jsonify({'error': 'Path parameter is required'}), 400
    try:
        content_bytes = fs.read_file(path) # Decompressed
        file_item = fs.get_file(path)
        if not file_item: raise FileNotFoundError()
        return send_file(
            io.BytesIO(content_bytes),
            mimetype='application/octet-stream',
            as_attachment=True,
            download_name=file_item.name
        )
    except FileNotFoundError: return jsonify({'error': 'File not found'}), 404
    except Exception as e: return jsonify({'error': str(e)}), 500

@app.route('/api/write_file', methods=['POST'])
def write_file_api():
    data = request.get_json()
    path = data.get('path')
    content_str = data.get('content', '')
    compression_choice = data.get('compression') # 'huffman', 'lz4', 'none', 'auto'
    if not path: return jsonify({'success': False, 'error': 'Path is required'}), 400

    content_bytes = content_str.encode('utf-8') # Assume text from textarea

    actual_compression = None
    if compression_choice == "auto":
        actual_compression = 'huffman' if compression_manager._is_text_file(content_bytes) else 'lz4'
    elif compression_choice in ['huffman', 'lz4']:
        actual_compression = compression_choice
    # else: actual_compression remains None (for 'none')

    if fs.write_file(path, content_bytes, actual_compression):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Could not write file'}), 400

@app.route('/api/delete', methods=['POST'])
def delete_api():
    data = request.get_json()
    path = data.get('path')
    if not path: return jsonify({'success': False, 'error': 'Path is required'}), 400
    if fs.delete(path):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Could not delete item (not found or non-empty dir?)'}), 400

@app.route('/api/import_file', methods=['POST'])
def import_file_api():
    if 'file' not in request.files: return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '': return jsonify({'error': 'No selected file'}), 400

    filename = os.path.basename(file.filename) # Basic sanitization
    content = file.read()
    # Create in current directory of VFS
    target_path = filename # Simplistic: import to current dir
    if fs.create_file(target_path, content, compression=None):
        return jsonify({'success': True, 'filename': filename})
    return jsonify({'error': 'Could not create file in virtual FS (name conflict or invalid?)'}), 500

@app.route('/api/compress_file', methods=['POST'])
def compress_file_api_route(): # Renamed to avoid conflict
    data = request.get_json()
    path = data.get('path')
    compression_type = data.get('compression_type') # 'huffman', 'lz4', 'auto'
    if not path or not compression_type:
        return jsonify({'error': 'Path and compression_type required'}), 400
    if compression_type == 'auto':
        compression_type = None
    file_item = fs.get_file(path)
    if not file_item: return jsonify({'error': 'File not found'}), 404

    # Decompress first to ensure we are compressing original content
    original_content = fs.read_file(path) # This gets decompressed data
    file_item.content = original_content # Temporarily set content to original
    file_item.compression = None # Mark as uncompressed for re-compression logic
    file_item.huffman_metadata = None
    # original_size is already correct, compressed_size will be updated by compress_file

    fs.compression_manager.compress_file(file_item, compression_type)
    return jsonify({'success': True, 'stats': file_item.get_stats()})


@app.route('/api/decompress_file', methods=['POST'])
def decompress_file_api_route(): # Renamed
    data = request.get_json()
    path = data.get('path')
    if not path: return jsonify({'error': 'Path required'}), 400
    file_item = fs.get_file(path)
    if not file_item: return jsonify({'error': 'File not found'}), 404
    if not file_item.compression:
        return jsonify({'success': False, 'message': 'File is not compressed'})

    decompressed_content = fs.compression_manager.decompress_file(file_item)
    file_item.content = decompressed_content
    file_item.compression = None
    file_item.huffman_metadata = None
    file_item.compressed_size = len(decompressed_content) # original_size remains the true original
    file_item.update_modified_time()
    return jsonify({'success': True, 'stats': file_item.get_stats()})

@app.route('/api/file_info', methods=['GET'])
def get_file_info_api():
    path = request.args.get('path')
    if not path: return jsonify({'error': 'Path required'}), 400
    file_item = fs.get_file(path)
    if not file_item: return jsonify({'error': 'File not found'}), 404

    stats = file_item.get_stats()
    stats['created'] = stats['created'].strftime('%Y-%m-%d %H:%M:%S')
    stats['modified'] = stats['modified'].strftime('%Y-%m-%d %H:%M:%S')
    comp_stats = compression_manager.get_compression_stats(file_item)
    return jsonify({'stats': stats, 'compression_stats': comp_stats})

@app.route('/api/save_fs_state', methods=['GET'])
def save_fs_state_api():
    try:
        buffer = io.BytesIO()
        fs.save_to_disk(buffer) # Uses pickle.dump(self, file_handle)
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name='filesystem_backup.fs',
            mimetype='application/octet-stream'
        )
    except Exception as e:
        return jsonify({'error': f"Error saving file system state: {e}"}), 500

@app.route('/api/load_fs_state', methods=['POST'])
def load_fs_state_api():
    global fs, compression_manager # We are replacing the global fs instance
    if 'file' not in request.files: return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '': return jsonify({'error': 'No selected file'}), 400
    try:
        loaded_fs = FileSystem.load_from_disk(io.BytesIO(file.read()))
        if isinstance(loaded_fs, FileSystem):
            fs = loaded_fs
            if fs.compression_manager is None:
                fs.set_compression_manager(compression_manager)
                compression_manager = fs.compression_manager # Update global CM ref

            return jsonify({'success': True, 'message': 'File system loaded.'})
        else:
            return jsonify({'error': 'Uploaded file is not a valid FileSystem object.'}), 400
    except Exception as e:
        return jsonify({'error': f"Error loading file system state: {e}"}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)