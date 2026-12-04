from abc import ABC, abstractmethod


class PermisosStrategy(ABC):
    """Strategy: cada rol define su conjunto de permisos."""

    @abstractmethod
    def permisos(self) -> list[str]: ...

    def tiene(self, permiso: str) -> bool:
        return permiso in self.permisos()