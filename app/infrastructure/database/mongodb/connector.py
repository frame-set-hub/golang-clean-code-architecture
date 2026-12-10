from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database


class MongoConnector:
    """Lazy PyMongo client and database accessor."""

    def __init__(
        self,
        uri: str,
        db_name: str,
        database: Database[dict[str, Any]] | None = None,
    ) -> None:
        self._uri = uri
        self._db_name = db_name
        self._client: MongoClient[dict[str, Any]] | None = None
        self._database: Database[dict[str, Any]] | None = database

    def get_database(self, database_name: str | None = None) -> Database[dict[str, Any]]:
        """Return the configured MongoDB database lazily."""
        if self._database is not None and database_name is None:
            return self._database
        if self._client is None:
            self._client = MongoClient(self._uri, connect=False)
        return self._client[database_name or self._db_name]

    def get_collection(self, model_cls: type[Any]) -> Collection[dict[str, Any]]:
        """Return the collection matching a model's table_name."""
        return self.get_database()[model_cls.table_name]

    def close(self) -> None:
        """Close the MongoClient if it was created."""
        if self._client is not None:
            self._client.close()
            self._client = None
