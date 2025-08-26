from pathlib import Path
import sqlite3
import json
from loguru import logger
import hashlib

import sqlite_vec
from src.common.config import get_config_value
from src.chunking.document import Document

class Directory:
    """This is for extracting text, tables, and images from a directory of documents,
        where documents include pdfs, docx, and doc"""
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.is_dir():
            raise NotADirectoryError(f"{self.path} is not a directory.")
        self.nodes = self._read()
        self.text = self._collate_text_from_nodes()

    def _read(self):
        """
        Reads all files in the directory using Document and returns a list of chunked documents.
        """
        nodes = []
        for file_path in self.path.glob('*'):
            if file_path.is_file():
                doc = Document(file_path)
                nodes.extend(doc.nodes)
        return nodes


    def as_db(self):
        # Embed existing nodes with an llm call
        # Open sqlite3 connection
        db = sqlite3.connect(":memory:")
        db.enable_load_extension(True)
        sqlite_vec.load(db)
        db.enable_load_extension(False)

        # Save all vectors 
        pass

    def _collate_text_from_nodes(self):
        class Text:
            def __init__(self, nodes):
                self.nodes = nodes
                self.plain = self._load_plain_text()
                self.tables = self._load_tables()
                self.elements = self._load_elements()
                self.md = None  # Optional: implement if needed

            def _load_plain_text(self):
                # Collate 'plain/text' and 'application/json' types
                return "\n".join([node.content.text for node in self.nodes if node.type in ('text/plain')])

            def _load_tables(self):
                return "\n".join([node.content for node in self.nodes if node.type == 'application/json'])
            
            def _load_elements(self):
                # Collate 'image/url-list' types
                return "\n".join([node.content.text for node in self.nodes if node.type == 'image/url-list'])

        return Text(self.nodes)
    
    def node_hash(self, node):
        """
        Generate a hash for a node using its JSON representation.
        """
        node_json = json.dumps({'type': node.type, 'content': str(node.content)}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(node_json.encode('utf-8')).hexdigest()

    def as_db(self, db_path=None):
        """
        Saves self.nodes to a local sqlite3 database at the given path.
        Each node is stored in the node_contents table with fields: type, content, hash.
        """
        db_path = db_path or Path(self.path).with_suffix('.db')
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS node_contents (
                type TEXT,
                content TEXT,
                hash TEXT PRIMARY KEY
            )
        """)
        for node in self.nodes:
            node_type = node.type
            # Ensure content is a string for storage
            node_content = json.dumps(str(node.content), ensure_ascii=False)
            node_hash = self.node_hash(node)
            c.execute(
                "INSERT OR REPLACE INTO node_contents (type, content, hash) VALUES (?, ?, ?)",
                (node_type, node_content, node_hash)
            )

        conn.commit()
        conn.close()
