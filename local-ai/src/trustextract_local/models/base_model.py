from abc import ABC, abstractmethod


class BaseLocalModel(ABC):
    @abstractmethod
    def predict(self, text: str) -> list[dict]:
        raise NotImplementedError
