from pathlib import Path
import os 
import pdfplumber
from typing import Dict, List, Tuple, Any
import json

from src.chunking.pdf.text import TopDownSerializeStrategy
from src.chunking.pdf.utils import create_unique_directory
from pathlib import Path
from loguru import logger

from src.chunking.pdf.formatting import GithubTableFormattingStrategy, UriFormattingStrategy
from src.index.schema import TextNode, NodeRelationship, RelatedNodeInfo

class Table():
    def __init__(self, raw_json : List[List[List]]):
        self.format_strategy = None
        self.rows = raw_json
        self.header = None
        self.text = self.get_text()
        self.nodes = self.as_nodes()

    def set_header(self, header):
        if len(header) != len(self.rows[1]):
            raise ValueError    
        else : self.header = header

    def get_text(self):
        return os.linesep.join(['<table_data>', self.format_strategy.format(self.rows), '</table_data>'])

    def as_nodes(self):
        if self.header == None:
            self.set_header(self.rows[0])
            raise Warning('Row 0 set as header')
        
        # Merge header and row
        nodes = [TextNode
                 (
            text=os.linesep.join(['<table_data>', self.header, self.format_strategy.format(row), '</table_data>'])
            ) for row in self.rows[1:]] 
        
        out = []
        # Hooking up the nodes
        for i, n in enumerate(nodes):
            if i > 0:
                n.relationships[NodeRelationship.PREVIOUS] = RelatedNodeInfo(node_id=nodes[i-1].node_id)
            if i < len(nodes) - 1:
                n.relationships[NodeRelationship.NEXT] = RelatedNodeInfo(node_id=nodes[i+1].node_id)            
            out.append(n)  
        return out


class DerivedTable(Table):
    def __init__(self, prev_table : Table, raw_json : List[List[List]]):
        self.prev_table = prev_table
        self.set_header(prev_table.rows[0])
        super().__init__(raw_json)


# --- Update Pdf to use SerializationStrategy ---
class Pdf():

    # This class uses the strategy pattern to combine functionality into the Pdf abstraction.
    def __init__(self, path, md_save_path=None, chunking=None, serialization=None, extraction=None, uri=None):
        self.path = Path(path)
        self._doc = pdfplumber.open(self.path)

        # Prepare saving
        self.sink_path = md_save_path or 'processed_sources'

        # Set processing strategies
        self.serialization = serialization or TopDownSerializeStrategy()
        self.chunking_strategy = NodesFromPageStrategy()

        # Prepare main features
        self.nodes = self.as_nodes()    
        
    def as_nodes(self, pdfplumber_tbl_settings=None) -> List:
        class DummyDoc:
            def __init__(self, text):
                self.text = text
            def __str__(self):
                return self.text
            
        output = []
        with pdfplumber.open(self.path) as pdf:
            for page in pdf.pages:
                # 1. Extract tables as list[list[list]] and y0
                tables = page.extract_tables(table_settings=pdfplumber_tbl_settings)
                table_objs = page.find_tables(table_settings=pdfplumber_tbl_settings)
                table_info = []
                for tbl_obj, tbl_data in zip(table_objs, tables):

                    # With y0
                    table_info.append((tbl_obj.bbox[1], 'application/json', json.dumps(tbl_data, ensure_ascii=False))) # bbox = (x0, y0, x1, y1)
                bboxes = [t.bbox for t in table_objs]

                # 2. Filter out characters in table bounding boxes
                def not_within_bboxes(obj):
                    v_mid = (obj["top"] + obj["bottom"]) / 2
                    h_mid = (obj["x0"] + obj["x1"]) / 2
                    for bbox in bboxes:
                        x0, top, x1, bottom = bbox
                        if (h_mid >= x0) and (h_mid < x1) and (v_mid >= top) and (v_mid < bottom):
                            return False
                    return True

                filtered_page = page.filter(not_within_bboxes)

                # 3. Extract lines with y0
                words = filtered_page.extract_words()
                # Group words by their 'top' (y0) value
                from collections import defaultdict
                line_dict = defaultdict(list)
                lines_with_y0 = []
                for w in words:
                    line_dict[w['top']].append(w['text'])
                for y0, line_words in line_dict.items():
                    line_text = ' '.join(line_words)
                    lines_with_y0.append((y0, 'text/plain', DummyDoc(line_text)))
                
                # 4. Extract images and y0 using existing strategy
                image_paths = []
                for img in page.images:

                    # Compose image object
                    im_tuple = (img['y0'], 'image/png', ImageExtractionStrategy().formatting_strategy.format(img['name']))
                    image_paths.append(im_tuple)

                # Compose and collate output list, sorted by y0, then reversed; y0 is at the bottom of the page.
                _ = sorted(image_paths + lines_with_y0 + table_info, key=lambda element: element[0])
                _.reverse() 
                # Append the each node to the output list.
                _ = [o[1:] for o in _]

                output.extend(_)
        return output

    def as_md(self, tbl_settings=None) -> Dict:
        """An exercise in formatting"""
        # Todo: decouple saving from extraction
        self.md_directory = create_unique_directory(Path(self.path).with_suffix('_md'))

        # Extract the images to the md folder.
        doc = MdExtractionStrategy(save_directory = self.md_directory)  # Creates folder and saves images to {save_directory}/images/...
        text = '\n'.join(
            [doc.extract(self.serialization.serialize(p, tbl_settings)) 
             for p in self._doc.pages])

        md_path = self.md_directory / Path(f'{self.path.stem}.md')
        with open(md_path, 'w') as file:
            file.write(text)
    
        return text


class ExtractionStrategy:
    def extract(self, page:pdfplumber.pdf.Page):
        raise NotImplementedError

class MdExtractionStrategy(ExtractionStrategy):
    def __init__(self, image_strategy = None, save_directory = None):
        self.savedir = save_directory
        self.image_strategy = image_strategy or ImageExtractionStrategy()

    def extract(self, page:pdfplumber.pdf.Page) -> str:
        # Save image in given folder
        if self.savedir is not None: 

            # Only save if Extrac
            print(f'pdf: saving images to {self.savedir}')
            self.image_strategy.extract(page, self.savedir)
        else:
            logger('skipping image save')

        text = page.extract_text()
        return text 
    # It would be great to use Pdf.extract(table_settings).save('/processes_sources')


class ImageExtractionStrategy(ExtractionStrategy):
    def __init__(self, formatting_strategy=None):
        self.formatting_strategy = formatting_strategy or UriFormattingStrategy()

    def extract_images(self, cur_page, md_document_directory, res=200) -> List:
        self.formatting_strategy = UriFormattingStrategy()
        """Saves images to md_document_directory and returns a list of image paths"""
        images = cur_page.images
        buffer = []
        for image in images:
            image_element_text = self.formatting_strategy.format(image['name'])
            
            # Check for reducancy        
            for filename in os.listdir(md_document_directory):
                if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                    if filename.lower().split('.')[-1].endswith(image['name']):
                        continue
                
            bbox = [
                image['x0'], 
                cur_page.cropbox[3]-image['y1'], # top, where origin is top left
                image['x1'], 
                cur_page.cropbox[3]-image['y0']  # bot, " 
                ]
            
            # Ensure bbox is not larger than page.
            if bbox[2] > cur_page.cropbox[2]:
                bbox[2] = cur_page.cropbox[2]
            if bbox[3] > cur_page.cropbox[3]:
                bbox[3] = cur_page.cropbox[3]
            
            img_page = cur_page.crop(bbox=bbox)
            img_obj = img_page.to_image(resolution=res)
            
            # messy
            _ = image_element_text.split('(')[-1]
            image_path = _.split(')')[0]
            image_path = Path(md_document_directory, image_path)
            image_path.parent.mkdir(parents=True, exist_ok=True)  # Ensure directory exists

            img_obj.save(image_path)
            buffer.append(image_path)
        return buffer
             
class NodesFromPageStrategy(ExtractionStrategy):
    def extract(self, page: pdfplumber.pdf.Page) -> List[Dict]:
        
        lines = page.get_textmap.to_string().split('\n')
        
        # Parameter
        text_node_line_size = 2

        nodes = [TextNode(text= '\n'.join(lines[i:i+text_node_line_size])) for i in range(0, len(lines), text_node_line_size)]
        

        out = []
        # Hooking up the nodes
        for i, n in enumerate(nodes):
            if i > 0:
                n.relationships[NodeRelationship.PREVIOUS] = RelatedNodeInfo(node_id=nodes[i-1].node_id)
            if i < len(nodes) - 1:
                n.relationships[NodeRelationship.NEXT] = RelatedNodeInfo(node_id=nodes[i+1].node_id)            
            out.append(n)  
        return out
# # Example usage
# project_folder = '/media/disk0/darren/testing/chatbot_api/experiment/darren/chunking_study'
# list_of_files = ['/primary_sources/0_新進同仁入職指南.pdf',
#                  '/processed_sources/1_關於神通資訊科技股份有限公司.pdf',
#                  '/primary_sources/精準定位 MTAN001-A.pdf']
# path = Path(f'{project_folder}{list_of_files[3]}')
# pdf = Pdf(path)
# nodes = pdf.as_nodes(extraction_config={"vertical":"lines_strict"})
# print('\n---\n'.join([n.text for n in nodes]))
# savdir= path.parents[1] / 'processed_sources' /  Path(path.stem)
# text = pdf.as_md(savdir)
