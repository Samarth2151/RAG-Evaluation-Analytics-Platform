from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, NoReturn

if TYPE_CHECKING:
    from chromadb.api import ClientAPI
    from chromadb.api.models.Collection import Collection

from app.core.config import settings
from app.services.rag.errors import VectorStoreUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VectorMatch:
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    content: str
    distance: float


class ChromaVectorStore:
    def __init__(self, client: ClientAPI | None = None) -> None:
        self._client = client
        self._collections: dict[str, Collection] = {}

    @staticmethod
    def collection_name_for_model(model_name: str, dimensions: int) -> str:
        identity = f"{model_name}:{dimensions}".encode("utf-8")
        digest = hashlib.sha256(identity).hexdigest()[:16]
        return f"rag_chunks_{digest}"

    def upsert_chunks(
        self,
        *,
        collection_name: str,
        chunk_ids: list[str],
        document_ids: list[str],
        filenames: list[str],
        page_numbers: list[int | None],
        chunk_indexes: list[int],
        contents: list[str],
        embeddings: list[list[float]],
    ) -> None:
        if not (
            len(chunk_ids)
            == len(document_ids)
            == len(filenames)
            == len(page_numbers)
            == len(chunk_indexes)
            == len(contents)
            == len(embeddings)
        ):
            raise ValueError("Vector record fields must have matching lengths.")
        if not chunk_ids:
            return
        metadatas: list[dict[str, str | int]] = []
        for document_id, filename, page_number, chunk_index in zip(
            document_ids,
            filenames,
            page_numbers,
            chunk_indexes,
            strict=True,
        ):
            metadata: dict[str, str | int] = {
                "document_id": document_id,
                "filename": filename,
                "chunk_index": chunk_index,
            }
            if page_number is not None:
                metadata["page_number"] = page_number
            metadatas.append(metadata)
        try:
            self._get_collection(collection_name).upsert(
                ids=chunk_ids,
                embeddings=embeddings,
                documents=contents,
                metadatas=metadatas,
            )
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma vector upsert failed")

    def get_existing_ids(
        self,
        collection_name: str,
        chunk_ids: list[str],
    ) -> set[str]:
        if not chunk_ids:
            return set()
        try:
            result = self._get_collection(collection_name).get(
                ids=chunk_ids,
                include=["metadatas"],
            )
            return set(result["ids"])
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma vector lookup failed")

    def get_document_ids(
        self,
        collection_name: str,
        document_id: str,
    ) -> list[str]:
        try:
            result = self._get_collection(collection_name).get(
                where={"document_id": document_id},
                include=["metadatas"],
            )
            return list(result["ids"])
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma document lookup failed")

    def delete_ids(self, collection_name: str, chunk_ids: list[str]) -> None:
        if not chunk_ids:
            return
        try:
            self._get_collection(collection_name).delete(ids=chunk_ids)
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma vector deletion failed")

    def delete_document(self, collection_name: str, document_id: str) -> None:
        try:
            self._get_collection(collection_name).delete(
                where={"document_id": document_id}
            )
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma document deletion failed")

    def query(
        self,
        *,
        collection_name: str,
        embedding: list[float],
        top_k: int,
        document_ids: list[str],
    ) -> list[VectorMatch]:
        if not document_ids:
            return []
        try:
            collection = self._get_collection(collection_name)
            record_count = collection.count()
            if not record_count:
                return []
            result_count = min(record_count, max(top_k * 4, top_k))
            result = collection.query(
                query_embeddings=[embedding],
                n_results=result_count,
                where={"document_id": {"$in": document_ids}},
                include=["documents", "metadatas", "distances"],
            )
            ids = result["ids"][0]
            documents = result["documents"][0]
            metadatas = result["metadatas"][0]
            distances = result["distances"][0]
            matches: list[VectorMatch] = []
            for chunk_id, content, metadata, distance in zip(
                ids,
                documents,
                metadatas,
                distances,
                strict=True,
            ):
                if content is None or metadata is None or distance is None:
                    continue
                document_id = metadata.get("document_id")
                filename = metadata.get("filename")
                page_number = metadata.get("page_number")
                if not isinstance(document_id, str) or not isinstance(filename, str):
                    continue
                matches.append(
                    VectorMatch(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        filename=filename,
                        page_number=(
                            page_number if isinstance(page_number, int) else None
                        ),
                        content=content,
                        distance=float(distance),
                    )
                )
            return matches
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma similarity search failed")

    def _get_collection(self, name: str) -> Collection:
        collection = self._collections.get(name)
        if collection is not None:
            return collection
        try:
            client = self._get_client()
            collection = client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"},
                embedding_function=None,
            )
            self._collections[name] = collection
            return collection
        except Exception as exc:
            self._raise_vector_error(exc, "Chroma collection initialization failed")

    def _get_client(self) -> ClientAPI:
        if self._client is None:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            settings.chromadb_persist_directory.expanduser().mkdir(
                parents=True,
                exist_ok=True,
            )
            self._client = chromadb.PersistentClient(
                path=str(settings.chromadb_persist_directory),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        return self._client

    @staticmethod
    def _raise_vector_error(exc: Exception, message: str) -> NoReturn:
        logger.error(message, extra={"exception_type": type(exc).__name__})
        raise VectorStoreUnavailableError() from exc


vector_store = ChromaVectorStore()
