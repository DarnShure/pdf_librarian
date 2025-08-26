from abc import abstractmethod
from common.config import get_config_value
from llm_tools.utils import get_model_path


class BasePlatform():
    @abstractmethod
    def getLLM():
        pass

    @abstractmethod
    def getEmbedding():
        pass


class HuggingFacePlatform(BasePlatform):
    embeddingDimension = 1024

    @staticmethod
    def getLLM():
        from llm_tools.langchain_adapter import LangchainAPIAdapterVllm
        return LangchainAPIAdapterVllm(
            route=get_config_value(
                ['llm_server', 'llm_url'],
                'http://localhost:5012/api/v1/llama8b/chat'
            ),
            is_llm_log=get_config_value(['llm_server', 'is_llm_log'], False)

        )

    @staticmethod
    def getEmbedding():
        # from langchain_community.embeddings.huggingface import HuggingFaceEmbeddings
        from llm_tools.models.llamaindex_emb import VllmEmbeddings
        return VllmEmbeddings(
            api_key=get_config_value(['llm_server', 'api_key'], 'test123'),
            base_url=get_config_value(['llm_server', 'embedding_url'], 'http://localhost:5041/v1'),
            is_emb_log=get_config_value(['llm_server', 'is_emb_log'], False)
        )


class AzurePlatform(BasePlatform):
    embeddingDimension = 3072

    @staticmethod
    def getLLM():
        from llm_tools.langchain_adapter import LangchainAPIAdapterAzure
        return LangchainAPIAdapterAzure(
            api_key=get_config_value(['llm_server', 'api_key'], ''),
            azure_endpoint=get_config_value(['llm_server', 'llm_url'], ''),
            is_llm_log=get_config_value(['llm_server', 'is_llm_log'], False)
        )

    @staticmethod
    def getEmbedding():
        from llama_index.embeddings.azure_openai import AzureOpenAIEmbedding
        return AzureOpenAIEmbedding(
            model="text-embedding-ada-002",
            deployment_name="my-custom-embedding",
            api_key=get_config_value(['llm_server', 'api_key'], ''),
            azure_endpoint=get_config_value(['llm_server', 'embedding_url'], ''),
            api_version="2024-08-01-preview",
        )


class VllmPlatform(BasePlatform):
    embeddingDimension = 1024

    @staticmethod
    def getLLM():
        from llm_tools.langchain_adapter import LangchainAPIAdapterVllmOpenai
        return LangchainAPIAdapterVllmOpenai(
            api_key=get_config_value(['llm_server', 'api_key'], 'test123'),
            base_url=get_config_value(
                ['llm_server', 'llm_url'],
                'http://localhost:5012/v1'
            ),
            reasoning=get_config_value(['llm_server', 'reasoning'], False),
            is_llm_log=get_config_value(['llm_server', 'is_llm_log'], False)
        )

    @staticmethod
    def getEmbedding():
        # from langchain_community.embeddings.huggingface import HuggingFaceEmbeddings
        from llm_tools.models.llamaindex_emb import VllmEmbeddings
        return VllmEmbeddings(
            api_key=get_config_value(['llm_server', 'api_key'], 'test123'),
            base_url=get_config_value(['llm_server', 'embedding_url'], 'http://localhost:5041/v1'),
            is_emb_log=get_config_value(['llm_server', 'is_emb_log'], False)
        )


if get_config_value(['platform', 'platform'], 'huggingFace') == 'huggingFace':
    Platform = HuggingFacePlatform
elif get_config_value(['platform', 'platform'], 'huggingFace') == 'vllm':
    Platform = VllmPlatform
else:
    Platform = AzurePlatform
