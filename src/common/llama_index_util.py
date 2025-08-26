from typing import List, Any
import numpy as np
from numpy.linalg import norm

from llama_index.core import VectorStoreIndex, Settings
from llama_index.core.schema import NodeRelationship, TransformComponent, BaseNode, NodeWithScore, QueryBundle
from llama_index.core.postprocessor.types import BaseNodePostprocessor
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.indices.base import BaseIndex
from llama_index.vector_stores.postgres import PGVectorStore
from llama_index.core.node_parser import LangchainNodeParser

from langchain.text_splitter import RecursiveCharacterTextSplitter

from sqlalchemy import MetaData
from sqlalchemy import make_url
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine

from common.indices import MiIndex
from common.config import get_config_value
from common.platform import Platform
from common.db import get_session

from db.db_update import get_all_chat_status
from .config import get_config
from index.index_chat_updater import IndexChatUpdater

CHUNK_SIZE = get_config_value(['review', 'chunk_size'], 1024)


class NodeOrderLabeler(TransformComponent):
    '''
    Add order label to nodes, excluded_embed_metadata_keys, excluded_llm_metadata_keys

    If sort by 'order', nodes will have same order as in the original document

    Testing this method can reduce cutted info. 

    order is set as: {source_doc_id}_xxx, where xxx is 0, 1, 2, 3, ..., order of nodes
    '''

    def __call__(self, nodes: List[BaseNode], **kwargs: Any) -> List[BaseNode]:
        roots: dict[str, BaseNode] = {}

        node_dict = {node.node_id: node for node in nodes}

        for node in nodes:
            n = node.relationships[NodeRelationship.SOURCE]
            if isinstance(n, list):
                n = n[0]
            source_id = n.node_id
            if source_id in roots:
                continue
            while NodeRelationship.PREVIOUS in node.relationships:
                n = node.relationships[NodeRelationship.PREVIOUS]
                if isinstance(n, list):
                    n = n[0]
                prev_id = n.node_id
                node = node_dict[prev_id]
            roots[source_id] = node

        for source_id, node in roots.items():
            i = 0
            while True:
                node.metadata['order'] = f'{source_id}_{i:03d}'
                node.excluded_embed_metadata_keys.append('order')
                node.excluded_llm_metadata_keys.append('order')
                if NodeRelationship.NEXT not in node.relationships:
                    break
                n = node.relationships[NodeRelationship.NEXT]
                if isinstance(n, list):
                    n = n[0]
                next_id = n.node_id
                node = node_dict[next_id]
                i += 1
        return nodes


class ReorderPostProcessor(BaseNodePostprocessor):
    '''
    Sort nodes by 'order'
    '''

    def _postprocess_nodes(self, nodes: List[NodeWithScore], query_bundle: QueryBundle | None = None) -> List[NodeWithScore]:
        nodes.sort(key=lambda x: x.node.metadata['order'])
        return nodes



class BaseAssistant(MiIndex):
    '''
    Manages loading, saving, creating, and getting indices by name.
    '''

    def __init__(self, name, llm, embeddings, included_context_metadata_keys: List[str] = list()) -> None:
        super().__init__(name)
        self.connection_string = get_config().get('db', {}).get('connection_uri', 'postgresql://postgres:admin@localhost')
        self.db = get_config().get('db', {}).get('vector_db_name', ':memory:')
        self.llm = llm
        Settings.embed_model = embeddings
        self.__indices: dict[str, BaseIndex] = {}
        self.__included_context_metadata_keys = included_context_metadata_keys
        self.__index_kwargs: dict[str, Any] = {
            'transformations': [
                self.get_text_splitter(),
                # NodeOrderLabeler(),
            ],
        }
        self.load_all()

    @staticmethod
    def get_text_splitter():
        return LangchainNodeParser(RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=int(CHUNK_SIZE * 0.2),
            is_separator_regex=True,
            separators=[
                "\n\n", "\n", "\t", " ", ",", "。", "，", "？", "！", "；", "「", "」", "『", "』",
                "【", "】", "（", "）", "《", "》", '.', '!', '?', ';',
            ]
        ))
        
    def chunking(self, text):
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=100)
        doc_data = text_splitter.split_text(text)
        # nodes=TalbleMergeCellChunking(doc.base_path, doc.file_path).determine_filetype_and_chunk()
        return doc_data

    def __getVectorTableName(self, chat_name):
        return "index_" + self.name + '_chat_' + chat_name + '_' + self.obj_name

    def __get_vector_store(self, chat_name):
        url = make_url(self.connection_string)
        port = '5432' if url.port is None else str(url.port)
        return PGVectorStore.from_params(
            database=self.db,
            host=url.host,
            password=url.password,
            port=port,
            user=url.username,
            table_name=self.__getVectorTableName(chat_name),
            embed_dim=Platform.embeddingDimension,  # openai embedding dimension
            hybrid_search=True
        )

    def drop_all_vector_table(self):
        with get_session() as session:
            chats = get_all_chat_status(session, "index1")
            for chat in chats.keys():
                self.drop_vector_table(chat)

    def drop_vector_table(self, chat_name):
        table_name = 'data_' + self.__getVectorTableName(chat_name)
        table_name = table_name.lower()
        engine = create_engine(
            f'{self.connection_string}/{self.db}',
            echo=False
        )
        base = declarative_base()
        metadata = MetaData()
        metadata.reflect(bind=engine)
        table = metadata.tables.get(table_name)
        if table is not None:
            del self.__indices[chat_name]
            import logging
            logging.info(f'Deleting {table_name} table')
            base.metadata.drop_all(engine, [table], checkfirst=True)

    def load_all(self):
        chat_names = IndexChatUpdater().get_all_chat_status(self.name)
        for chat_name in chat_names:
            vector_store = self.__get_vector_store(chat_name)
            index = VectorStoreIndex.from_vector_store(vector_store=vector_store, show_progress=True, **self.__index_kwargs)
            self.__indices[chat_name] = index

    def has_index(self, chat_name: str):
        return chat_name in self.__indices

    def get_index(self, chat_name: str):
        return self.__indices[chat_name]

    def create_index(self, chat_name: str):
        self.__indices[chat_name] = VectorStoreIndex.from_vector_store(
            vector_store=self.__get_vector_store(chat_name),
            show_progress=True,
            **self.__index_kwargs,
        )
        return self.__indices[chat_name]

    def getIndexForUpdate(self, chat_name):

        # Creates an new index if it does not already exist.
        if not self.has_index(chat_name):
            index = self.create_index(chat_name)
        else:
            index = self.get_index(chat_name)
        return index

    def cos_sim(self, a, b):
        return (np.array(a) @ np.array(b).T) / (norm(np.array(a)) * norm(np.array(b)))

    def get_included_context_metadata_keys(self):
        return self.__included_context_metadata_keys

    def get_all_nodes(self, chat_name: str):
        if not self.has_index(chat_name):
            raise ValueError(f'RAG Index {chat_name} not found')
        index = self.get_index(chat_name)
        retriever = index.as_retriever()
        nodes = retriever.retrieve('')
        return nodes

    def get_node(self, chat_name: str, node_id: str):
        if not self.has_index(chat_name):
            raise ValueError(f'RAG Index {chat_name} not found')
        index = self.get_index(chat_name)
        retriever = index.as_retriever()
        nodes = retriever.retrieve('', filters={'node_id': node_id})
        if len(nodes) == 0:
            return None
        return nodes[0]

    def get_text_embedding(self, text: str):
        embeddings = Settings.embed_model.get_text_embedding(text)
        return embeddings

    def get_embed_model(self, text: str):
        return Settings.embed_model
