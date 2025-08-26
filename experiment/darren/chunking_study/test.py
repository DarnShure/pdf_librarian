import datetime
import json
from pandas import DataFrame as df
from llama_index.core import VectorStoreIndex
from llama_index.core.ingestion import IngestionPipeline
from abc import abstractmethod, ABC
import os
from pathlib import Path

# This script makes an excel of the answers of an RAG system.
# It runs document ingestion of all paths listed in DOC,
# and asks questions provided in the stem file.

class Evaluator(ABC):
    def __init__(self):
        self.name = None 
        self.session = None
        self.parent_dir = Path(__file__).resolve().parent

    #  Template method
    def run(self, stem:str) -> None:
        start = datetime.datetime.now()
        test = self.read_test(stem)
        paths = self.validate_sources(test['primary_sources'])
        self.prepare_materials(paths) 
        self.answer_questions(test['questions'])
        self.write_xlsx(test['questions'])
        print('Time taken: ' + datetime.datetime.now() - start)

    @abstractmethod
    def answer_questions(self, test : list[dict])-> list[dict]:
        pass
            
    @abstractmethod
    def prepare_materials(self, primary_sources: list[Path]):
        pass

    @abstractmethod
    def get_name(self)-> str:
        return 'dummy'
    

    def validate_sources(self, files: list[str]) -> list[Path]:
        sources = []
        try: 
            for f in files:
                if os.path.isfile(f):
                    sources.append(Path(f))
        except Exception as e:
            print(e)
        return(sources)

    def read_test(self, stem = 'general_test'):
        with open(self.parent_dir / 'tests' / Path(stem).with_suffix('.json'), 'r') as f:
            test = json.load(f)
        return test
    
    def write_xlsx(self, test : list[dict]):
        """Writes test answers in ./results excel file."""

        _ = df(test)
        _.to_excel(str(self.get_title()) + '.xlsx') 

    def get_title(self) -> Path:

        # Naming format
        self.session = datetime.datetime.now().strftime('%m_%d_%H%M_%S')
        signature = self.get_name() + '-' + self.session
        file_path = self.parent_dir / 'results' / signature
        return file_path


# RAG using llamaindex and pdfplumber.
class MyRagEvaluator(Evaluator):
    def __init__(self):
        super().__init__()
        self.nodes = []
        self.transforms = []
        self.pipeline : IngestionPipeline = None  # Llamaindex Ingestion Pipeline
        self.pipeline_name = 'null'  # Defined during chunk_nodes
        self.name = 'null'

        from llama_index.core import Settings
        from common.platform import Platform
        from llm_tools.langchain_adapter import LangchainAPIAdapterVllmOpenai

        # Load llm.
        self.llm = LangchainAPIAdapterVllmOpenai(
            base_url="http://localhost:5013/v1", # Port 5042 for Llama 7B
            api_key="test123",
            reasoning=True
        )

        # Changing the llamaindex context global default.
        Settings.embed_model = Platform.getEmbedding()

    def prepare_materials(self, primary_sources: list[Path]):
        
        if self.nodes == []: 
            secondary_sources = self.extract_text(primary_sources) # This uses pdfplumber, libreoffice, and ./pdfs
            nodes = self._chunk_nodes(secondary_sources)
        else: nodes = self.nodes
        
        self.load_retrieval(nodes)
        self._load_generation_engine()   

    def get_name(self) -> None:
        self.name = '_'.join([self.llm.model, self.pipeline_name])  # TODO: add embedding model to this
        try:
            self.name = self.name.replace('/','-')  # Huggingface llms have '[/\]' in their name.
            self.name = self.name.replace('\\','-')
        except Exception as e:
            print(e)
        return self.name

    def answer_questions(self, test) -> list[dict]:
        for q in test:
            res = self.engine.query(q['question'])
            q['answer'] = res.response
            q['context'] = '\n---\n'.join(
                ['\n'.join([n.get_content(),n.node.mimetype,'score: '+ str(n.score)]
                           )
                 for n in res.source_nodes]
                 )
        return test

    def extract_text(self, paths: list[Path]) ->  list[Path]:
        from experiment.darren.chunking_study.reader_dev.pdf_reader import Reader     
        my_reader = Reader()  
        out = []

        # Batch all [docx, doc] to pdfs.    
        pdf_paths = [self._convert_to_pdf(x) for x in paths]

        # Extract text using reader.
        for p in pdf_paths:
            try:
                extracted_text = my_reader._read(p)  # Core
                
                # Save in different folder
                p = p.parents[1] / 'processed_sources' / p.stem 
                p = p.with_suffix('.txt')                
                with open(p, 'w') as f:
                    print(extracted_text, file = f)
                out.append(p)
            except Exception as e:
                print(f'\nCould not extract text from {p}...\n {e}')
        return out

    def _convert_to_pdf(self, p : Path) -> Path:
        from experiment.darren.chunking_study.reader_dev import doc_conversion
        if p.suffix == '.docx':  
            return Path(doc_conversion.run(p , p.parents[1] / 'processed_sources'))
        
    # Load different text-splitters.
    def _chunk_nodes(self, paths : list[Path]):
        from llama_index.core.node_parser import SentenceSplitter
        from llama_index.core import Document
        if self.pipeline == None:
            splitter = SentenceSplitter(
                chunk_size=1024,
                chunk_overlap=20,
            )
            self.transforms = [splitter]
            self.pipeline = IngestionPipeline(
                transformations= self.transforms
            )
        self.pipeline_name = '_'.join([type(x).__name__ for x in self.transforms])
        doc = None
        for p in paths:
            
            # Validate and load plaintext document
            if p.exists() and p.suffix == '.txt':
                with open(p, 'r') as f:
                    my_text = f.read() 
                    doc = Document(text = my_text)
            self.nodes = self.nodes + self.pipeline.run(documents=[doc])
        
            # Record the node text...
            node_file = f'{p.parents[1]}/processed_sources/{p.stem}_{self.pipeline_name}_nodes.txt' #  filepath hardcoded
            with open(node_file, 'w') as f: 
                for node in self.nodes:
                    print(node.text, '\n---\n', file= f)
            return self.nodes

    def load_retrieval(self, nodes: list[str])-> VectorStoreIndex:
        from llama_index.core import VectorStoreIndex
        self.index = VectorStoreIndex(nodes) 

    def _load_generation_engine(self) -> None:
        self.engine = self.index.as_query_engine(llm  = self.llm)

class ChatbotApi(Evaluator):
    def __init__(self):
        self.nodes = []
        self.pipeline_name = 'null'
        self.url = 'http://localhost:5489/api/v1/index1/chats/my_chunking_test/generate'
        
    def prepare_materials(self, primary_sources: list[Path]):
        # Test chatbot_api
        import requests
        url = 'http://localhost:5489/api/v1/index1/chats/my_chunking_test/docs'

        payload =  { "basepath": "/media/disk0/darren/testing/chatbot_api/experiment/darren/chunking_study/", 
                    "file_count": 1, 
                    "files": [ { "file_name": f"{x.name}", "directory": "primary_sources", "status": "Update" } \
                              for x in primary_sources ] }

        with requests.post(url=url, stream=True, json=payload) as response:
            for chunk in response.iter_content(chunk_size=100):
                if chunk:
                    c = chunk.decode("utf-8", errors="ignore")
                    if c is not None:
                        print(chunk.decode('utf-8', errors='ignore'), end="", flush=True)

    def get_name(self) -> None:
        self.name = '_'.join([self.llm.model, self.pipeline_name])  # TODO: add embedding model to this
        try:
            self.name = self.name.replace('/','-')  # Huggingface llms have '[/\]' in their name.
            self.name = self.name.replace('\\','-')
        except Exception as e:
            print(e)
        return self.name

    def answer_questions(self, test) -> list[dict]:
        import requests
        for question in test['questions']:
            text_buffer = ''
            #Convert test format
            q = question['question']
            payload = {
                "messages": [
                    {
                        "role": "system",
                        "content": "You're a helpful assistant."
                    },
                    {
                        "role": "user",
                        "content": f"{q}"
                    },
                ]
            }
            with requests.post(url=self.url, stream=True, json=payload) as response:
                for chunk in response.iter_content(chunk_size=100):
                    if chunk:
                        c = chunk.decode("utf-8", errors="ignore")
                        if c is not None:
                            text_buffer += chunk.decode('utf-8', errors='ignore')
                print(text_buffer, end="", flush=True)
                question['answer'] = text_buffer
                print("")
        return test

# run
if __name__ == '__main__':
    from experiment.darren.chunking_study.reader_dev.pdf import PdfExtractor
    from pathlib import Path

    project_folder = Path(__file__).parent
    list_of_files = ['primary_sources/0_新進同仁入職指南.pdf',
                    'processed_sources/1_關於神通資訊科技股份有限公司.pdf'
                    
                    
                    
                    ]
    

    my_path = project_folder / Path(list_of_files[1])
    
    # Node parser
    pdf = PdfExtractor(my_path)
    nodes = pdf.as_nodes()

    # # Optional: save nodes into processed sources
    # with open(f'{my_path.parents[1]}/processed_sources/pdf_parser_{my_path.stem}.txt', 'a') as file:
    #     [print('\n---\n' + n.get_content() + '\n---\n', file=file) for n in nodes]
    
    # Optional
    # my_rag_evaluator = MyRagEvaluator()
    # my_rag_evaluator.nodes = nodes
    # my_rag_evaluator.run('test10')