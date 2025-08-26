from typing import List

from llama_index.core.schema import  NodeWithScore, QueryBundle
from llama_index.core.postprocessor.types import BaseNodePostprocessor

from common.config import get_config_value

CHUNK_SIZE = get_config_value(['review', 'chunk_size'], 1024)




class ScoreFilterPostProcessor(BaseNodePostprocessor):
    '''
    Remove nodes with score less than threshold
    '''
    threshold: float

    def _postprocess_nodes(self, nodes: List[NodeWithScore], query_bundle: QueryBundle | None = None) -> List[NodeWithScore]:
        return [node for node in nodes if node.score is not None and node.score >= self.threshold]


class MetaFilterPostProcessor(BaseNodePostprocessor):
    '''
    Extend excluded LLM metadata keys for nodes
    '''
    included_llm_metadata_keys: List[str]

    def get_excluded_metadata_keys(self, matadata_keys: List[str]):
        return list(set(matadata_keys) - set(self.included_llm_metadata_keys))

    def _postprocess_nodes(self, nodes: List[NodeWithScore], query_bundle: QueryBundle | None = None) -> List[NodeWithScore]:
        list(map(lambda node: node.node.excluded_llm_metadata_keys.extend(self.get_excluded_metadata_keys(list(node.node.metadata.keys()))), nodes))
        return nodes
