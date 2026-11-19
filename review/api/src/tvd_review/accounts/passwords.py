"""Password hashing behind an interface, so that the algorithm can change without touching the accounts' code."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher


class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, password: str) -> str:
        """A salted hash of ``password``, safe to store."""

    @abstractmethod
    def verify(self, password: str, hashed: str) -> bool:
        """Whether ``password`` is the one ``hashed`` was made from."""


class Argon2PasswordHasher(PasswordHasher):
    """Argon2id, the winner of the Password Hashing Competition, with pwdlib's default cost."""

    def __init__(self) -> None:
        self._context = PasswordHash((Argon2Hasher(),))

    def hash(self, password: str) -> str:
        return self._context.hash(password)

    def verify(self, password: str, hashed: str) -> bool:
        return self._context.verify(password, hashed)
