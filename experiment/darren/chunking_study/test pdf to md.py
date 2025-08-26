import pdfplumber
from pathlib import Path
import logging
from reader.pdf import Pdf
import logging
from reader.utils import create_unique_directory
import os

# we want to make sure the cwd of interpreter is that of the current script
# because vs code does some weird things, that I previously did not know about!!
os.chdir(os.path.dirname(os.path.abspath(__file__)))
logging.getLogger('pdfminer.pdfpage').setLevel(logging.CRITICAL)

if __name__ == '__main__':

    # Example usage
    project_directory = '/media/disk0/darren/testing/chatbot_api/experiment/darren/chunking_study'
    list_of_files = ['primary_sources/0_新進同仁入職指南.pdf',
                     'processed_sources/1_關於神通資訊科技股份有限公司.pdf',
                     'primary_sources/精準定位 MTAN001-A.pdf']
    
    pdf = Pdf(Path(project_directory, list_of_files[2]))
    # # Optional: 
    # nodes = pdf.as_nodes(extraction_config={"vertical":"lines_strict"})
    # print('\n---\n'.join([n.text for n in nodes]))

