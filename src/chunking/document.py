import os
import docx
from docx.table import Table
from docx.text.paragraph import Paragraph
import llama_index.core.schema as LlamaIndexSchema
from llama_index.core.node_parser.relational.base_element import Element, BaseElementNodeParser


from llama_index.core import SimpleDirectoryReader
import json
from typing import List, Tuple, Any
from pydantic import BaseModel
import json
import re
from loguru import logger
import docx2txt
import re
import pdfplumber

from src.chunking.pdf.pdf import Pdf
logger.info('pdfplumber Version: ', pdfplumber.__version__)


class Node(BaseModel):
    type: str
    content: Any


class DocxReader:
    def __init__(self):
        self.metadata = {}

    def read(self, file_path: str) -> List[Node]:
        self.metadata = {'file_path': file_path}
        document_list = []
        file = docx.Document(file_path)
        temp_pagraph_text = ''
        pre_is_paragraph_mode = True
        for item in file.iter_inner_content():
            if isinstance(item, Paragraph):
                if pre_is_paragraph_mode:
                    temp_pagraph_text += f"{item.text}\n"
                else:
                    if temp_pagraph_text.strip():
                        doc_obj = LlamaIndexSchema.Document(text=temp_pagraph_text)
                        doc_obj.metadata.update(self.metadata)
                        document_list.append(Node(type='text/plain', content=doc_obj))
                    temp_pagraph_text = ""
                    pre_is_paragraph_mode = True
            elif isinstance(item, Table):
                document_list.append(Node(type='application/json', content=self._table_to_dict(item)))
                pre_is_paragraph_mode = False
        else:
            if temp_pagraph_text.strip():
                doc_obj = LlamaIndexSchema.Document(text=temp_pagraph_text)
                doc_obj.metadata.update(self.metadata)
                document_list.append(Node(type='text/plain', content=doc_obj))
        return document_list

    def _table_to_dict(self, table: Table) -> List[LlamaIndexSchema.Document]:
        """
        Convert Table to list of Document in .docx

        :params table: The table content converted to list of Documents

        :return: List of Document from table
        """
        table_content = []
        if table.rows:
            headers = [h.text for h in table.rows[0].cells]
            for row in table.rows[1:]:
                row_content = dict()
                for i in range(len(headers)):
                    header_contant_dict = {headers[i]: row.cells[i].text}
                    row_content.update(header_contant_dict)
                row_content_j = json.dumps(row_content, ensure_ascii=False)
                single_document = LlamaIndexSchema.Document(text=row_content_j)
                single_document.metadata.update(self.metadata)
                table_content += [single_document]

        return table_content
    

class PdfReader:
    def read(self, filepath: str) -> List[Node]:
        return [Node(type=node[0], content=node[1]) for node in Pdf(filepath).nodes]



class DocReader:
    def __init__(self, parent):
        self.parent = parent

    @staticmethod
    def _doc_to_docx_converter(doc_file_path: str) -> str:
        """
        Convert Microsoft old word version(.doc) to new version(.docx), save to same folder and keep old ones, raise `ValueError` if input file path do not exist or not a .doc format

        :params doc_file_path: File path of .doc file
        :return: New file(.docx) path
        """
        new_docx_path = ''
        if not os.path.exists(doc_file_path):
            raise ValueError(f'File in path{doc_file_path} dont exist')
        elif not doc_file_path.endswith('.doc'):
            raise ValueError('File not .doc format')
        else:
            try:
                dir_path = os.path.dirname(doc_file_path)
                temp_dir_path = dir_path + '/temp_docx_file/'
                if not os.path.exists(temp_dir_path):
                    os.mkdir(temp_dir_path)

                cmd = f'soffice --headless --convert-to docx --outdir "{temp_dir_path}" "{doc_file_path}"'
                os.system(cmd)
                new_docx_path = temp_dir_path + os.path.basename(doc_file_path) + 'x'
            except:
                raise Exception('Error occur in transforming doc file')
            finally:
                return new_docx_path
    
    def read(self, doc_file_path: str) -> List[Node]:
        docx_file_path = self._doc_to_docx_converter(doc_file_path)
        document_list = []
        try:
            document_list = DocxReader(docx_file_path)
        except:
            document_list = []
            raise Exception(f'Failed to read {docx_file_path}')
        finally:
            os.remove(docx_file_path)
            return document_list


class NonDocxReader:
    def __init__(self, parent):
        self.parent = parent

    def read(self, non_doc_path) -> List[Node]:
        """
        Convert all non-docx file to list of Document by `SimpleDirectoryReader()`

        :params file_name: The file name to apply on

        :return: List of Document from PDF etc
        """
        result = []
        non_docx = SimpleDirectoryReader(input_files=[non_doc_path]).load_data()
        self.metadata = {'file_path': non_doc_path}
        for document in non_docx:
            # Remove nulls in Documents
            document.text = document.text.replace('\x00', '')
            document.metadata.update(self.metadata)
            result.append(Node(type='text/plain', content=document))

        return result
    

class FAQReader:
    def __init__(self, parent):
        self.parent = parent

    def read(self, faq_path: str, faq_prefix: list[str] = ['Q:', 'Question:', '問:', '問題:']) -> List[Node]:
        """
        Reads FAQ format and chunk into table dict and vice versa
        chunk by a predefined faq prefix
        :param faq_path: Path of the FAQ file
        :param faq_prefix: List of prefixes that indicate the start of a question
        :return: List of chunked Nodes ready to load into vectorstore
        """
        document_list = []
        try:
            # Collect all text from the document
            all_text = docx2txt.process(faq_path)
            
            chunks = self.split_with_multiple_separators(all_text, faq_prefix)
            # If no chunks were created, add the entire text as one chunk
            if not chunks:
                chunks = [all_text]
            
            # Create Document objects for each chunk
            for chunk in chunks:
                if chunk:  # Skip empty chunks
                    doc_obj = LlamaIndexSchema.Document(text=chunk)
                    doc_obj.metadata.update(self.metadata)
                    document_list.append(Node(type='text/FAQ', content=doc_obj))
                    
        except Exception as e:
            logger.error(f"Error processing FAQ file: {e}")
            
        return document_list
    
    def split_with_multiple_separators(self, text, faq_prefix):
        """
        Split text by multiple separators and keep the separators in the result
        
        :param text: Text to split
        :param faq_prefix: List of separator strings
        :return: List of text chunks
        """
        _format = '|'.join(f'{re.escape(sep)}' for sep in faq_prefix) #non-capturing group.
        qa_pairs = re.findall(rf"({_format})(.*?)(?={_format}|$)", text, re.DOTALL)

        return [f"{q.strip()} {text.strip()}" for q, text in qa_pairs]


class Document:

    def __init__(self, document_path: str):
        """
        Initialize Document with a single path string.
        Sets up metadata and splits path into directories and file name.
        """
        self.file_path = document_path
        self.dirs, self.file_name = self._get_dir_and_file_name(document_path)
        self.metadata = {
            'file_name': self.file_name,
            'directories': self.dirs,
            'file_path': document_path
        }
        self.filetype = self._determine_filetype()
        self.reading_strategy = self._set_reading_strategy()
        self.nodes = self.reading_strategy.read(self.file_path)

    def _determine_filetype(self):
        ext = os.path.splitext(self.file_path)[1].lower()
        if ext == '.docx':
            if "FAQ" in self.file_name or "Q&A" in self.file_name:
                return 'faq'
            return 'docx'
        elif ext == '.doc':
            return 'doc'
        elif ext == '.pdf':
            return 'pdf'
        else:
            return 'other'

    def _set_reading_strategy(self):
        if self.filetype == 'faq':
            return FAQReader()
        elif self.filetype == 'docx':
            return DocxReader()
        elif self.filetype == 'doc':
            return DocReader()
        elif self.filetype == 'pdf':
            return PdfReader()
        else:
            return NonDocxReader(self)

    def _get_dir_and_file_name(self, document_path) -> tuple[list, str]:
        """
        Gets all directory name and file name from given file path

        :params document_path: Path of the file

        :returns: Returns two values, first is list of every directory on the path, second is the file name
        """
        path_dir_list = list(filter(lambda x: x != '..', os.path.dirname(document_path).split(os.path.sep)))
        file_name = os.path.basename(document_path)
        return path_dir_list, file_name

