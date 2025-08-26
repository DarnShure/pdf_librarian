
from abc import ABC, abstractmethod
from typing import Dict, TypeVar, Type
from fastapi import HTTPException

class MiIndex(ABC):
    __obj_indices: Dict[str, 'MiIndex'] = {}

    def __init__(self, name: str) -> None:
        self.name = name
        self.obj_name = MiIndex.__indexString(name, self.__class__.__name__)
        if self.obj_name in MiIndex.__obj_indices:
            raise HTTPException(
                status_code=404,
                detail=f'Duplicated name "{self.obj_name}" for MiIndex:{type(self)}'
            )
        MiIndex.__obj_indices[self.obj_name] = self

    @classmethod
    def get_obj(cls: Type['T'], index_name: str) -> 'T':
        index_name = cls.__indexString(index_name, cls.__name__)
        index = MiIndex.__obj_indices.get(index_name, None)
        if index is None:
            # print(cls.__indices.keys)
            raise HTTPException(
                status_code=404,
                detail=f'Index `{index_name}` does not exist!'
            )
        if isinstance(index, cls):
            return index
        raise TypeError(f'Index `{index_name}` is not type of {cls.__name__}, but {type(index).__name__}({type(index)}). Please call `{type(index).__name__}.get_index(\'{index_name}\')` instead. ')

    @staticmethod
    def __indexString(index: str, class_name: str):
        return f"{index}_{class_name}"


T = TypeVar('T', bound=MiIndex)
