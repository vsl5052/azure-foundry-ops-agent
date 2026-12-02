from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from azure.core.credentials import TokenCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from azure.search.documents.models import QueryType, VectorizedQuery

from foundry_ops.config import get_azure_credential
from foundry_ops.models import DocumentChunk, SearchHit


def build_ops_index_schema(index_name: str, vector_dimensions: int = 1536) -> SearchIndex:
    """Define hybrid vector + semantic Azure AI Search index aligned with AI-103."""
    fields = [
        SimpleField(name="chunk_id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="source_path", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="heading_path", type=SearchFieldDataType.String),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SimpleField(name="has_table", type=SearchFieldDataType.Boolean, filterable=True),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=vector_dimensions,
            vector_search_profile_name="ops-hnsw-profile",
        ),
    ]

    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="ops-hnsw")],
        profiles=[
            VectorSearchProfile(
                name="ops-hnsw-profile",
                algorithm_configuration_name="ops-hnsw",
            )
        ],
    )

    semantic_search = SemanticSearch(
        default_configuration_name="ops-semantic-config",
        configurations=[
            SemanticConfiguration(
                name="ops-semantic-config",
                prioritized_fields=SemanticPrioritizedFields(
                    title_field=SemanticField(field_name="heading_path"),
                    content_fields=[SemanticField(field_name="content")],
                ),
            )
        ],
    )

    return SearchIndex(
        name=index_name,
        fields=fields,
        vector_search=vector_search,
        semantic_search=semantic_search,
    )


class AzureSearchIndexBackend:
    """Keyless Entra ID adapter around Azure AI Search index management and queries."""

    def __init__(
        self,
        endpoint: str,
        index_name: str,
        credential: TokenCredential | None = None,
        vector_dimensions: int = 1536,
    ) -> None:
        self.endpoint = endpoint
        self.index_name = index_name
        self.vector_dimensions = vector_dimensions
        self._credential = credential or get_azure_credential()
        self._index_client = SearchIndexClient(
            endpoint=self.endpoint,
            credential=self._credential,
        )
        self._search_client = SearchClient(
            endpoint=self.endpoint,
            index_name=self.index_name,
            credential=self._credential,
        )

    def ensure_index(self) -> SearchIndex:
        schema = build_ops_index_schema(
            index_name=self.index_name,
            vector_dimensions=self.vector_dimensions,
        )
        return self._index_client.create_or_update_index(schema)

    def upload_chunks(
        self,
        chunks: Sequence[DocumentChunk],
        vectors: Sequence[list[float]] | None = None,
    ) -> int:
        if not chunks:
            return 0
        if vectors is not None and len(vectors) != len(chunks):
            raise ValueError("vectors length must match chunks length")

        docs: list[dict[str, Any]] = []
        for idx, chunk in enumerate(chunks):
            record: dict[str, Any] = {
                "chunk_id": chunk.chunk_id,
                "source_path": chunk.source_path,
                "heading_path": chunk.heading_path,
                "content": chunk.content,
                "has_table": bool(chunk.metadata.get("has_table", False)),
            }
            if vectors is not None:
                record["content_vector"] = vectors[idx]
            docs.append(record)

        uploaded = 0
        batch_size = 100
        for start in range(0, len(docs), batch_size):
            results = self._search_client.upload_documents(documents=docs[start : start + batch_size])
            uploaded += sum(1 for r in results if r.succeeded)
        return uploaded

    def search(
        self,
        query: str,
        top_k: int = 3,
        query_vector: list[float] | None = None,
        use_semantic: bool = True,
    ) -> list[SearchHit]:
        vector_queries = (
            [
                VectorizedQuery(
                    vector=query_vector,
                    k_nearest_neighbors=max(top_k * 2, 5),
                    fields="content_vector",
                )
            ]
            if query_vector is not None
            else None
        )

        search_kwargs: dict[str, Any] = {
            "search_text": query,
            "top": top_k,
            "select": ["chunk_id", "source_path", "heading_path", "content"],
        }
        if vector_queries:
            search_kwargs["vector_queries"] = vector_queries
        if use_semantic:
            search_kwargs["query_type"] = QueryType.SEMANTIC
            search_kwargs["semantic_configuration_name"] = "ops-semantic-config"

        hits: list[SearchHit] = []
        for item in self._search_client.search(**search_kwargs):
            raw_score = item.get("@search.reranker_score") or item.get("@search.score") or 0.0
            hits.append(
                SearchHit(
                    chunk_id=str(item["chunk_id"]),
                    source_path=str(item["source_path"]),
                    heading_path=str(item.get("heading_path", "")),
                    content=str(item["content"]),
                    score=max(0.0, float(raw_score)),
                )
            )
        return hits
