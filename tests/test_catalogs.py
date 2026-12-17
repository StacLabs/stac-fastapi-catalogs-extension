"""Tests for the Catalogs extension."""

from datetime import datetime
from unittest.mock import AsyncMock

import attr
import pytest
from fastapi import Query, Request
from pydantic import BaseModel, ValidationError
from stac_fastapi.api.app import StacApi
from stac_fastapi.api.models import create_request_model
from stac_fastapi.types.config import ApiSettings
from stac_fastapi.types.core import BaseCoreClient
from stac_fastapi.types.search import (
    APIRequest,
    BaseSearchGetRequest,
    BaseSearchPostRequest,
    _bbox_converter,
)
from stac_pydantic.api.collections import Collections
from stac_pydantic.catalog import Catalog
from stac_pydantic.collection import Collection
from stac_pydantic.item import Item
from stac_pydantic.item_collection import ItemCollection
from stac_pydantic.shared import BBox
from starlette.responses import JSONResponse, Response
from starlette.status import HTTP_200_OK
from starlette.testclient import TestClient
from typing_extensions import Annotated

from stac_fastapi_catalogs_extension import (
    CATALOGS_AGGREGATION_CONFORMANCE,
    CATALOGS_COLLECTION_SEARCH_CONFORMANCE,
    CATALOGS_CORE_CONFORMANCE,
    CatalogChildrenRequest,
    CatalogCollectionItemsRequest,
    CatalogCollectionsRequest,
    CatalogsAggregationExtension,
    CatalogsExtension,
    CatalogsGetRequest,
    CatalogsSearchExtension,
    CatalogsTransactionExtension,
    SubCatalogsRequest,
)
from stac_fastapi_catalogs_extension.client import (
    AsyncBaseCatalogsClient,
    AsyncCatalogsAggregationClient,
    AsyncCatalogsSearchClient,
)
from stac_fastapi_catalogs_extension.types import Catalogs, Children, ObjectUri


class DummyCoreClient(BaseCoreClient):
    """Dummy core client for testing."""

    def all_collections(self, *args, **kwargs):
        return {"collections": [], "links": []}

    def get_collection(self, *args, **kwargs):
        raise NotImplementedError

    def get_item(self, *args, **kwargs):
        raise NotImplementedError

    def get_search(self, *args, **kwargs):
        raise NotImplementedError

    def post_search(self, *args, **kwargs):
        raise NotImplementedError

    def item_collection(self, *args, **kwargs):
        raise NotImplementedError


class DummyCatalogsClient(AsyncBaseCatalogsClient, AsyncCatalogsSearchClient):
    """Dummy catalogs client for testing."""

    async def get_catalogs(
        self,
        limit: int | None = None,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> Catalogs | Response:
        return Catalogs(
            catalogs=[
                Catalog(
                    type="Catalog",
                    id="test-catalog-1",
                    description="Test Catalog 1",
                    stac_version="1.0.0",
                    links=[],
                ),
                Catalog(
                    type="Catalog",
                    id="test-catalog-2",
                    description="Test Catalog 2",
                    stac_version="1.0.0",
                    links=[],
                ),
            ],
            links=[],
            numberMatched=2,
            numberReturned=2,
        )

    async def create_catalog(
        self, catalog: Catalog, request: Request | None = None, **kwargs
    ) -> Catalog | Response:
        return Catalog(
            type="Catalog",
            id=catalog.id,
            description=catalog.description or "Created catalog",
            stac_version="1.0.0",
            links=[],
        )

    async def get_catalog(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> Catalog | Response:
        return Catalog(
            type="Catalog",
            id=catalog_id,
            description=f"Catalog {catalog_id}",
            stac_version="1.0.0",
            links=[],
        )

    async def update_catalog(
        self,
        catalog_id: str,
        catalog: Catalog,
        request: Request | None = None,
        **kwargs,
    ) -> Catalog | Response:
        return Catalog(
            type="Catalog",
            id=catalog_id,
            description=catalog.description or f"Updated {catalog_id}",
            stac_version="1.0.0",
            links=[],
        )

    async def delete_catalog(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> None:
        return None

    async def get_catalog_collections(
        self,
        catalog_id: str,
        limit: int | None = None,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> Collections | Response:
        return {
            "collections": [
                {
                    "type": "Collection",
                    "id": "test-collection",
                    "description": "Test Collection",
                    "extent": {
                        "spatial": {"bbox": [[-180, -90, 180, 90]]},
                        "temporal": {"interval": [[None, None]]},
                    },
                    "license": "proprietary",
                    "links": [
                        {"rel": "root", "href": "/", "type": "application/json"},
                        {
                            "rel": "self",
                            "href": f"/catalogs/{catalog_id}/collections/test-collection",
                            "type": "application/json",
                        },
                    ],
                }
            ],
            "links": [
                {"rel": "root", "href": "/", "type": "application/json"},
                {
                    "rel": "self",
                    "href": f"/catalogs/{catalog_id}/collections",
                    "type": "application/json",
                },
            ],
        }

    async def get_sub_catalogs(
        self,
        catalog_id: str,
        limit: int | None = None,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> Catalogs | Response:
        return Catalogs(
            catalogs=[
                Catalog(
                    type="Catalog",
                    id=f"{catalog_id}-sub-1",
                    description=f"Sub-catalog of {catalog_id}",
                    stac_version="1.0.0",
                    links=[],
                )
            ],
            links=[],
            numberMatched=1,
            numberReturned=1,
        )

    async def create_sub_catalog(
        self,
        catalog_id: str,
        catalog: Catalog | ObjectUri,
        request: Request | None = None,
        **kwargs,
    ) -> Catalog | Response:
        catalog_id_val = catalog.id

        description = None
        if isinstance(catalog, Catalog):
            description = catalog.description or f"Sub-catalog of {catalog_id}"
        else:
            description = f"Sub-catalog of {catalog_id}"

        result = Catalog(
            type="Catalog",
            id=catalog_id_val,
            description=description,
            stac_version="1.0.0",
            links=[],
        )
        if isinstance(catalog, ObjectUri):
            # Linking an existing catalog: the spec requires 200, not 201.
            return JSONResponse(
                content=result.model_dump(mode="json", exclude_none=True),
                status_code=HTTP_200_OK,
            )
        return result

    async def create_catalog_collection(
        self,
        catalog_id: str,
        collection: Collection | ObjectUri,
        request: Request | None = None,
        **kwargs,
    ) -> Collection | Response:
        collection_id_val = collection.id

        description = None
        if isinstance(collection, Collection):
            description = collection.description or f"Collection in {catalog_id}"
        else:
            description = f"Collection in {catalog_id}"

        result = Collection(
            type="Collection",
            id=collection_id_val,
            description=description,
            extent={
                "spatial": {"bbox": [[-180, -90, 180, 90]]},
                "temporal": {"interval": [[None, None]]},
            },
            license="proprietary",
            links=[],
        )
        if isinstance(collection, ObjectUri):
            # Linking an existing collection: the spec requires 200, not 201.
            return JSONResponse(
                content=result.model_dump(mode="json", exclude_none=True),
                status_code=HTTP_200_OK,
            )
        return result

    async def get_catalog_collection(
        self,
        catalog_id: str,
        collection_id: str,
        request: Request | None = None,
        **kwargs,
    ) -> Collection | Response:
        return Collection(
            type="Collection",
            id=collection_id,
            description=f"Collection {collection_id} in {catalog_id}",
            extent={
                "spatial": {"bbox": [[-180, -90, 180, 90]]},
                "temporal": {"interval": [[None, None]]},
            },
            license="proprietary",
            links=[],
        )

    async def unlink_catalog_collection(
        self,
        catalog_id: str,
        collection_id: str,
        request: Request | None = None,
        **kwargs,
    ) -> None:
        return None

    async def update_catalog_collection(
        self,
        catalog_id: str,
        collection_id: str,
        collection: Collection,
        request: Request | None = None,
        **kwargs,
    ) -> Collection | Response:
        return collection

    async def get_catalog_collection_items(
        self,
        catalog_id: str,
        collection_id: str,
        bbox: list[float] | None = None,
        datetime: str | datetime | None = None,
        limit: int | None = 10,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> ItemCollection | Response:
        features = [
            Item(
                type="Feature",
                id="test-item",
                geometry={"type": "Point", "coordinates": [0, 0]},
                bbox=[0, 0, 0, 0],
                datetime="2024-01-01T00:00:00Z",
                properties={"datetime": "2024-01-01T00:00:00Z"},
                links=[],
                assets={},
            )
        ]

        if bbox is not None:
            if not (bbox[0] <= 0 <= bbox[2] and bbox[1] <= 0 <= bbox[3]):
                features = []

        if datetime is not None:
            if isinstance(datetime, str):
                if "2024-01-01" not in datetime:
                    features = []

        if limit is not None and len(features) > limit:
            features = features[:limit]

        return ItemCollection(
            type="FeatureCollection",
            features=features,
            links=[],
        )

    async def get_catalog_collection_item(
        self,
        catalog_id: str,
        collection_id: str,
        item_id: str,
        request: Request | None = None,
        **kwargs,
    ) -> Item | Response:
        return Item(
            type="Feature",
            id=item_id,
            geometry={"type": "Point", "coordinates": [0, 0]},
            bbox=[0, 0, 0, 0],
            datetime="2024-01-01T00:00:00Z",
            properties={"datetime": "2024-01-01T00:00:00Z"},
            links=[],
            assets={},
        )

    async def get_catalog_children(
        self,
        catalog_id: str,
        limit: int | None = None,
        token: str | None = None,
        type: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> Children | Response:
        base_url = "http://testserver"
        all_children = [
            Catalog(
                id=f"{catalog_id}-child-1",
                type="Catalog",
                description="Child catalog",
                stac_version="1.0.0",
                links=[
                    {
                        "rel": "self",
                        "href": f"{base_url}/catalogs/{catalog_id}-child-1",
                    },
                    {"rel": "root", "href": f"{base_url}/"},
                    {"rel": "parent", "href": f"{base_url}/catalogs/{catalog_id}"},
                ],
            ),
            Collection(
                id="collection-1",
                type="Collection",
                description="Child collection",
                stac_version="1.0.0",
                license="proprietary",
                extent={
                    "spatial": {"bbox": [[-180, -90, 180, 90]]},
                    "temporal": {"interval": [[None, None]]},
                },
                links=[
                    {
                        "rel": "self",
                        "href": (
                            f"{base_url}/catalogs/{catalog_id}"
                            "/collections/collection-1"
                        ),
                    },
                    {"rel": "root", "href": f"{base_url}/"},
                    {"rel": "parent", "href": f"{base_url}/catalogs/{catalog_id}"},
                ],
            ),
        ]

        # Filter by type if provided
        if type:
            filtered_children = [
                child
                for child in all_children
                if (
                    type == "Catalog"
                    and isinstance(child, Catalog)
                    and not isinstance(child, Collection)
                )
                or (type == "Collection" and isinstance(child, Collection))
            ]
        else:
            filtered_children = all_children

        return Children(
            children=filtered_children,
            links=[
                {
                    "rel": "self",
                    "href": f"{base_url}/catalogs/{catalog_id}/children",
                },
                {"rel": "root", "href": f"{base_url}/"},
                {"rel": "parent", "href": f"{base_url}/catalogs/{catalog_id}"},
            ],
            numberMatched=len(filtered_children),
            numberReturned=len(filtered_children),
        )

    async def get_catalog_conformance(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> dict | Response:
        return {
            "conformsTo": [
                "https://api.stacspec.org/v1.0.0/core",
                "https://api.stacspec.org/v1.0.0/multi-tenant-catalogs",
            ]
        }

    async def get_catalog_queryables(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> dict | Response:
        return {
            "queryables": [
                {"name": "datetime", "type": "string"},
                {"name": "platform", "type": "string"},
            ]
        }

    async def unlink_sub_catalog(
        self,
        catalog_id: str,
        sub_catalog_id: str,
        request: Request | None = None,
        **kwargs,
    ) -> None:
        return None

    async def get_all_descendant_collections(
        self,
        catalog_id: str,
        request: Request | None = None,
        **kwargs,
    ) -> list[str]:
        return ["test-collection", "test-collection-2"]

    async def catalog_search_get(
        self,
        catalog_id: str,
        collections: list[str] | None = None,
        ids: list[str] | None = None,
        bbox: list[float] | None = None,
        intersects: str | None = None,
        datetime: str | None = None,
        limit: int | None = None,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> ItemCollection | Response:
        return ItemCollection(
            type="FeatureCollection",
            features=[
                Item(
                    type="Feature",
                    id="test-item",
                    geometry={"type": "Point", "coordinates": [0, 0]},
                    bbox=[0, 0, 0, 0],
                    datetime="2024-01-01T00:00:00Z",
                    properties={"datetime": "2024-01-01T00:00:00Z"},
                    links=[],
                    assets={},
                )
            ],
            links=[],
        )

    async def catalog_search_post(
        self,
        catalog_id: str,
        search_request: BaseSearchPostRequest,
        request: Request | None = None,
        **kwargs,
    ) -> ItemCollection | Response:
        return ItemCollection(
            type="FeatureCollection",
            features=[
                Item(
                    type="Feature",
                    id="test-item",
                    geometry={"type": "Point", "coordinates": [0, 0]},
                    bbox=[0, 0, 0, 0],
                    datetime="2024-01-01T00:00:00Z",
                    properties={"datetime": "2024-01-01T00:00:00Z"},
                    links=[],
                    assets={},
                )
            ],
            links=[],
        )


@pytest.fixture
def core_client() -> DummyCoreClient:
    """Fixture for core client."""
    return DummyCoreClient()


@pytest.fixture
def catalogs_client() -> DummyCatalogsClient:
    """Fixture for catalogs client."""
    return DummyCatalogsClient()


@pytest.fixture
def client(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> TestClient:
    """Fixture for test client with transactions enabled."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
            CatalogsTransactionExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        yield test_client


@pytest.fixture
def client_with_transactions(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> TestClient:
    """Fixture for test client with transactions enabled."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
            CatalogsTransactionExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        yield test_client


@pytest.fixture
def client_readonly(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> TestClient:
    """Fixture for test client with transactions disabled (read-only)."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        yield test_client


def test_get_catalogs(client: TestClient) -> None:
    """Test GET /catalogs endpoint."""
    response = client.get("/catalogs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "catalogs" in data
    assert len(data["catalogs"]) == 2
    assert data["catalogs"][0]["id"] == "test-catalog-1"
    assert data["numberMatched"] == 2
    assert data["numberReturned"] == 2


def test_create_catalog(client: TestClient) -> None:
    """Test POST /catalogs endpoint."""
    catalog_data = {
        "type": "Catalog",
        "id": "new-catalog",
        "description": "A new test catalog",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client.post("/catalogs", json=catalog_data)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["id"] == "new-catalog"
    assert data["description"] == "A new test catalog"


def test_get_catalog(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id} endpoint."""
    response = client.get("/catalogs/test-catalog-1")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "test-catalog-1"
    assert data["description"] == "Catalog test-catalog-1"


def test_update_catalog(client: TestClient) -> None:
    """Test PUT /catalogs/{catalog_id} endpoint."""
    catalog_data = {
        "type": "Catalog",
        "id": "test-catalog-1",
        "description": "Updated description",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client.put("/catalogs/test-catalog-1", json=catalog_data)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "test-catalog-1"


def test_update_catalog_collection(client: TestClient) -> None:
    """Test PUT /catalogs/{catalog_id}/collections/{collection_id} endpoint."""
    collection_data = {
        "type": "Collection",
        "id": "collection-1",
        "description": "Updated collection description",
        "stac_version": "1.0.0",
        "license": "MIT",
        "extent": {
            "spatial": {"bbox": [[-180, -90, 180, 90]]},
            "temporal": {"interval": [["2021-01-01T00:00:00Z", None]]},
        },
        "links": [],
    }
    response = client.put(
        "/catalogs/test-catalog-1/collections/collection-1", json=collection_data
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "collection-1"
    assert data["description"] == "Updated collection description"


def test_delete_catalog(client: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id} endpoint."""
    response = client.delete("/catalogs/test-catalog-1")
    assert response.status_code == 204, response.text


def test_get_catalog_collections(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/collections endpoint."""
    response = client.get("/catalogs/test-catalog-1/collections")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "collections" in data
    assert len(data["collections"]) == 1
    assert data["collections"][0]["id"] == "test-collection"


def test_create_catalog_collection(client: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/collections endpoint."""
    collection_data = {
        "type": "Collection",
        "id": "new-collection",
        "description": "A new collection",
        "extent": {
            "spatial": {"bbox": [[-180, -90, 180, 90]]},
            "temporal": {"interval": [[None, None]]},
        },
        "license": "proprietary",
        "links": [],
    }
    response = client.post("/catalogs/test-catalog-1/collections", json=collection_data)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["id"] == "new-collection"


def test_get_catalog_collection(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/collections/{collection_id} endpoint."""
    response = client.get("/catalogs/test-catalog-1/collections/test-collection")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "test-collection"


def test_unlink_catalog_collection(client: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id}/collections/{collection_id} endpoint."""
    response = client.delete("/catalogs/test-catalog-1/collections/test-collection")
    assert response.status_code == 204, response.text


def test_get_catalog_collection_items(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/collections/{collection_id}/items endpoint."""
    response = client.get("/catalogs/test-catalog-1/collections/test-collection/items")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 1
    assert data["features"][0]["id"] == "test-item"


def test_get_catalog_collection_items_with_bbox(client: TestClient) -> None:
    """Test GET .../items with bbox filter."""
    params = {"bbox": "-1,-1,1,1"}
    response = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items", params=params
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["features"]) == 1
    assert data["features"][0]["id"] == "test-item"

    params_out = {"bbox": "10,10,20,20"}
    response_out = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items", params=params_out
    )
    assert response_out.status_code == 200, response_out.text
    assert len(response_out.json()["features"]) == 0


def test_get_catalog_collection_items_with_datetime(client: TestClient) -> None:
    """Test GET .../items with datetime filter."""
    params = {"datetime": "2024-01-01T00:00:00Z"}
    response = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items", params=params
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["features"]) == 1

    params_out = {"datetime": "2023-01-01T00:00:00Z"}
    response_out = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items", params=params_out
    )
    assert response_out.status_code == 200, response_out.text
    assert len(response_out.json()["features"]) == 0


def test_get_catalog_collection_item(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/collections/{collection_id}/items/{item_id}."""
    response = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items/test-item"
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "test-item"


def test_get_sub_catalogs(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/catalogs endpoint."""
    response = client.get("/catalogs/test-catalog-1/catalogs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "catalogs" in data
    assert len(data["catalogs"]) == 1
    assert data["catalogs"][0]["id"] == "test-catalog-1-sub-1"


def test_create_sub_catalog(client: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/catalogs endpoint."""
    catalog_data = {
        "type": "Catalog",
        "id": "new-sub-catalog",
        "description": "A new sub-catalog",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client.post("/catalogs/test-catalog-1/catalogs", json=catalog_data)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["id"] == "new-sub-catalog"


def test_create_sub_catalog_with_object_uri(client: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/catalogs with ObjectUri (Mode B - linking)."""
    object_uri_data = {"id": "existing-catalog"}
    response = client.post("/catalogs/test-catalog-1/catalogs", json=object_uri_data)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "existing-catalog"
    assert data["type"] == "Catalog"


def test_create_catalog_collection_with_object_uri(client: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/collections with ObjectUri (Mode B - linking)."""
    object_uri_data = {"id": "existing-collection"}
    response = client.post("/catalogs/test-catalog-1/collections", json=object_uri_data)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "existing-collection"
    assert data["type"] == "Collection"


def test_link_routes_declare_200_and_201_in_openapi(client: TestClient) -> None:
    """Both create-or-link POST routes document 200 (linked) and 201 (created)."""
    paths = client.get("/api").json()["paths"]
    for path in (
        "/catalogs/{catalog_id}/collections",
        "/catalogs/{catalog_id}/catalogs",
    ):
        responses = paths[path]["post"]["responses"]
        assert {"200", "201"} <= responses.keys(), (path, responses)


def test_get_catalog_children(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/children endpoint."""
    response = client.get("/catalogs/test-catalog-1/children")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "children" in data
    assert len(data["children"]) == 2
    assert data["numberMatched"] == 2


def test_get_catalog_children_required_links(client: TestClient) -> None:
    """Test children response includes links required by Children v1.0.0."""
    response = client.get("/catalogs/test-catalog-1/children")
    assert response.status_code == 200, response.text
    data = response.json()

    # Response links MUST include root, parent, and self
    response_rels = {link["rel"] for link in data["links"]}
    assert {"root", "parent", "self"} <= response_rels

    # Each entity in children MUST include a self link
    for child in data["children"]:
        child_rels = {link["rel"] for link in child["links"]}
        assert "self" in child_rels


def test_children_model_requires_links() -> None:
    """Test Children model enforces required link relations."""
    with pytest.raises(ValidationError, match="missing required"):
        Children(
            children=[],
            links=[{"rel": "self", "href": "http://testserver/children"}],
        )

    with pytest.raises(ValidationError, match="rel='self'"):
        Children(
            children=[
                Catalog(
                    id="child-1",
                    type="Catalog",
                    description="Child catalog",
                    stac_version="1.0.0",
                    links=[],
                )
            ],
            links=[
                {"rel": "self", "href": "http://testserver/children"},
                {"rel": "root", "href": "http://testserver/"},
                {"rel": "parent", "href": "http://testserver/"},
            ],
        )


def test_get_catalog_children_with_type_filter(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/children with type filter."""
    response = client.get("/catalogs/test-catalog-1/children?type=Catalog")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "children" in data
    assert len(data["children"]) == 1
    assert data["children"][0]["type"] == "Catalog"
    assert data["numberMatched"] == 1
    assert data["numberReturned"] == 1


def test_get_catalog_conformance(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/conformance endpoint."""
    response = client.get("/catalogs/test-catalog-1/conformance")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "conformsTo" in data
    assert len(data["conformsTo"]) > 0


def test_get_catalog_queryables(client: TestClient) -> None:
    """Test GET /catalogs/{catalog_id}/queryables endpoint."""
    response = client.get("/catalogs/test-catalog-1/queryables")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "queryables" in data
    assert len(data["queryables"]) > 0


def test_unlink_sub_catalog(client: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id}/catalogs/{sub_catalog_id} endpoint."""
    response = client.delete("/catalogs/test-catalog-1/catalogs/test-catalog-1-sub-1")
    assert response.status_code == 204, response.text


def test_get_catalog_collection_items_invalid_bbox_string(client: TestClient) -> None:
    """Test that a garbage bbox string returns 400 Bad Request."""
    params = {"bbox": "not,a,bounding,box"}
    response = client.get(
        "/catalogs/test-catalog-1/collections/test-collection/items", params=params
    )
    # The _bbox_converter in CatalogCollectionItemsRequest triggers a 400 error
    # on invalid strings
    assert response.status_code == 400
    assert "invalid bbox" in response.json()["detail"]


def test_landing_page_includes_catalogs_links(client: TestClient) -> None:
    """Test that landing page includes catalogs links."""
    response = client.get("/")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "links" in data
    # The catalogs extension should be registered and provide links
    # Check if any link exists (the exact catalogs link depends on extension registration)
    assert len(data["links"]) > 0


# --- READ-ONLY MODE TESTS (enable_transactions=False) ---


def test_readonly_get_catalogs(client_readonly: TestClient) -> None:
    """Test GET /catalogs works in read-only mode."""
    response = client_readonly.get("/catalogs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "catalogs" in data


def test_readonly_create_catalog_disabled(client_readonly: TestClient) -> None:
    """Test POST /catalogs returns 405 in read-only mode."""
    catalog_data = {
        "type": "Catalog",
        "id": "new-catalog",
        "description": "A new test catalog",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client_readonly.post("/catalogs", json=catalog_data)
    assert response.status_code == 405


def test_readonly_update_catalog_disabled(client_readonly: TestClient) -> None:
    """Test PUT /catalogs/{catalog_id} returns 405 in read-only mode."""
    catalog_data = {
        "type": "Catalog",
        "id": "test-catalog-1",
        "description": "Updated description",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client_readonly.put("/catalogs/test-catalog-1", json=catalog_data)
    assert response.status_code == 405


def test_readonly_delete_catalog_disabled(client_readonly: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id} returns 405 in read-only mode."""
    response = client_readonly.delete("/catalogs/test-catalog-1")
    assert response.status_code == 405


def test_readonly_create_collection_disabled(client_readonly: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/collections returns 405 in read-only mode."""
    collection_data = {
        "type": "Collection",
        "id": "new-collection",
        "description": "A new collection",
        "extent": {
            "spatial": {"bbox": [[-180, -90, 180, 90]]},
            "temporal": {"interval": [[None, None]]},
        },
        "license": "proprietary",
        "links": [],
    }
    response = client_readonly.post(
        "/catalogs/test-catalog-1/collections", json=collection_data
    )
    assert response.status_code == 405


def test_readonly_unlink_collection_disabled(client_readonly: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id}/collections/{collection_id} returns 405."""
    response = client_readonly.delete(
        "/catalogs/test-catalog-1/collections/test-collection"
    )
    assert response.status_code == 405


def test_readonly_create_subcatalog_disabled(client_readonly: TestClient) -> None:
    """Test POST /catalogs/{catalog_id}/catalogs returns 405 in read-only mode."""
    catalog_data = {
        "type": "Catalog",
        "id": "new-sub-catalog",
        "description": "A new sub-catalog",
        "stac_version": "1.0.0",
        "links": [],
    }
    response = client_readonly.post(
        "/catalogs/test-catalog-1/catalogs", json=catalog_data
    )
    assert response.status_code == 405


def test_readonly_unlink_subcatalog_disabled(client_readonly: TestClient) -> None:
    """Test DELETE /catalogs/{catalog_id}/catalogs/{sub_catalog_id} is disabled."""
    response = client_readonly.delete(
        "/catalogs/test-catalog-1/catalogs/test-catalog-1-sub-1"
    )
    # Route is not registered, so we get 404 (Not Found)
    assert response.status_code == 404


def test_readonly_conformance_excludes_transaction_class(
    client_readonly: TestClient,
) -> None:
    """Test that transaction conformance class is not present in read-only mode."""
    response = client_readonly.get("/catalogs/test-catalog-1/conformance")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "conformsTo" in data
    transaction_class = (
        "https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/transaction"
    )
    assert transaction_class not in data["conformsTo"]


def test_enabled_conformance_includes_transaction_class(client: TestClient) -> None:
    """Test that transaction conformance class is present when enabled."""
    response = client.get("/catalogs/test-catalog-1/conformance")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "conformsTo" in data
    transaction_class = (
        "https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/transaction"
    )
    assert transaction_class in data["conformsTo"]


def test_enabled_conformance_includes_collection_search_class() -> None:
    """Test that collection search conformance is present when advertised.

    The route model is composed with the Collection Search Basics
    (``bbox``, ``datetime``, ``limit``) so the advertised
    ``collection-search`` and ``simple-query`` classes reflect parameters
    the route actually binds. The marker class is also asserted in the
    root landing page ``conformsTo``, as the spec requires.
    """
    settings = ApiSettings()
    catalogs_client = RecordingCatalogsClient()
    api = StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
                catalog_collections_get_request_model=create_request_model(
                    model_name="CatalogCollectionsGetRequest",
                    base_model=CatalogCollectionsRequest,
                    mixins=[CollectionSearchBasicsRequest],
                    request_type="GET",
                ),
                conformance_classes=[
                    *CATALOGS_CORE_CONFORMANCE,
                    *CATALOGS_COLLECTION_SEARCH_CONFORMANCE,
                ],
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        response = test_client.get("/catalogs/test-catalog-1/conformance")
        root_response = test_client.get("/")
        search_response = test_client.get(
            "/catalogs/test-catalog-1/collections",
            params={"bbox": "-1,-1,1,1"},
        )
    assert response.status_code == 200, response.text
    data = response.json()
    assert "conformsTo" in data
    for conformance_class in CATALOGS_COLLECTION_SEARCH_CONFORMANCE:
        assert conformance_class in data["conformsTo"]
    # The spec requires the marker class in the root landing page conformsTo
    assert root_response.status_code == 200, root_response.text
    marker_class = (
        "https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#collection-search"
    )
    assert marker_class in root_response.json()["conformsTo"]
    assert search_response.status_code == 200, search_response.text
    assert catalogs_client.received["bbox"] == (-1.0, -1.0, 1.0, 1.0)


def test_hide_alternate_parents_flag() -> None:
    """Test that hide_alternate_parents flag is properly stored in app.state."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=DummyCatalogsClient(),
                settings=settings.model_dump(),
                hide_alternate_parents=True,
            ),
        ],
    )
    assert hasattr(api.app.state, "catalogs_hide_alternate_parents")
    assert api.app.state.catalogs_hide_alternate_parents is True


def test_hide_alternate_parents_flag_default() -> None:
    """Test that hide_alternate_parents defaults to False."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=DummyCatalogsClient(),
                settings=settings.model_dump(),
            ),
        ],
    )
    assert hasattr(api.app.state, "catalogs_hide_alternate_parents")
    assert api.app.state.catalogs_hide_alternate_parents is False


def test_search_extension_registered() -> None:
    """Test that CatalogsSearchExtension is properly registered."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=DummyCatalogsClient(),
                settings=settings.model_dump(),
            ),
            CatalogsSearchExtension(
                client=DummyCatalogsClient(),
                search_get_request_model=BaseSearchGetRequest,
                search_post_request_model=BaseSearchPostRequest,
                settings=settings.model_dump(),
            ),
        ],
    )
    assert hasattr(api.app.state, "catalogs_conformance_classes")
    assert (
        "https://api.stacspec.org/v1.0.0/item-search"
        in api.app.state.catalogs_conformance_classes
    )
    assert (
        "https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/search"
        in api.app.state.catalogs_conformance_classes
    )


def test_catalog_search_get(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> None:
    """Test GET /catalogs/{catalog_id}/search endpoint."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
            CatalogsSearchExtension(
                client=catalogs_client,
                search_get_request_model=BaseSearchGetRequest,
                search_post_request_model=BaseSearchPostRequest,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        response = test_client.get("/catalogs/test-catalog-1/search?limit=10")
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "FeatureCollection"
        assert len(data["features"]) == 1
        assert data["features"][0]["id"] == "test-item"


def test_catalog_search_get_with_filters(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> None:
    """Test GET /catalogs/{catalog_id}/search with query parameters."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
            CatalogsSearchExtension(
                client=catalogs_client,
                search_get_request_model=BaseSearchGetRequest,
                search_post_request_model=BaseSearchPostRequest,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        response = test_client.get(
            "/catalogs/test-catalog-1/search?"
            "collections=test-collection&"
            "ids=test-item&"
            "limit=5"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "FeatureCollection"


def test_catalog_search_post(
    core_client: DummyCoreClient, catalogs_client: DummyCatalogsClient
) -> None:
    """Test POST /catalogs/{catalog_id}/search endpoint."""
    settings = ApiSettings()
    api = StacApi(
        settings=settings,
        client=core_client,
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
            ),
            CatalogsSearchExtension(
                client=catalogs_client,
                search_get_request_model=BaseSearchGetRequest,
                search_post_request_model=BaseSearchPostRequest,
                settings=settings.model_dump(),
            ),
        ],
    )
    with TestClient(api.app) as test_client:
        search_request = {
            "collections": ["test-collection"],
            "limit": 10,
        }
        response = test_client.post(
            "/catalogs/test-catalog-1/search", json=search_request
        )
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "FeatureCollection"
        assert len(data["features"]) == 1
        assert data["features"][0]["id"] == "test-item"


def test_get_all_descendant_collections() -> None:
    """Test that get_all_descendant_collections is implemented."""
    catalogs_client = DummyCatalogsClient()
    # Verify the method exists and is callable
    assert hasattr(catalogs_client, "get_all_descendant_collections")
    assert callable(catalogs_client.get_all_descendant_collections)


@attr.s
class WidenedCatalogCollectionsRequest(CatalogCollectionsRequest):
    """Stand-in for a model composed with the collection search extensions."""

    sortby: Annotated[str | None, Query(description="Sort")] = attr.ib(default=None)
    q: Annotated[str | None, Query(description="Free text")] = attr.ib(default=None)


@attr.s
class CollectionSearchBasicsRequest(APIRequest):
    """Stand-in for the upstream collection-search base class parameters.

    Mixed onto the catalog collections model so a test app satisfies the
    ``collection-search`` Basics (``bbox``, ``datetime``, ``limit``) it
    advertises.
    """

    bbox: Annotated[
        BBox | None,
        Query(description="Bounding box to filter collections"),
    ] = attr.ib(
        default=None,
        converter=lambda x: _bbox_converter(x) if x is not None else None,
    )
    datetime: Annotated[
        str | None, Query(description="Datetime to filter collections")
    ] = attr.ib(default=None)


class RecordingCatalogsClient(DummyCatalogsClient):
    """Records the kwargs the collections route binds."""

    def __init__(self) -> None:
        self.received: dict = {}

    async def get_catalog_collections(
        self,
        catalog_id: str,
        limit: int | None = None,
        token: str | None = None,
        request: Request | None = None,
        **kwargs,
    ) -> Collections | Response:
        self.received = {"limit": limit, "token": token, **kwargs}
        return await super().get_catalog_collections(
            catalog_id=catalog_id, limit=limit, token=token, request=request
        )


def _app_with(catalogs_client, **model_overrides) -> StacApi:
    settings = ApiSettings()
    return StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=catalogs_client,
                settings=settings.model_dump(),
                **model_overrides,
            )
        ],
    )


def test_request_models_default_to_current_classes() -> None:
    """An unmodified extension keeps the models register() used before."""
    extension = CatalogsExtension(client=DummyCatalogsClient())
    assert extension.catalogs_get_request_model is CatalogsGetRequest
    assert extension.catalog_collections_get_request_model is CatalogCollectionsRequest
    assert (
        extension.catalog_collection_items_get_request_model
        is CatalogCollectionItemsRequest
    )
    assert extension.sub_catalogs_get_request_model is SubCatalogsRequest
    assert extension.catalog_children_get_request_model is CatalogChildrenRequest


def test_request_model_must_subclass_default() -> None:
    """Injected request models must subclass the route's default model."""
    with pytest.raises(TypeError, match="catalog_collections_get_request_model"):
        CatalogsExtension(
            client=DummyCatalogsClient(),
            catalog_collections_get_request_model=CatalogsGetRequest,
        )

    with pytest.raises(TypeError, match="catalogs_get_request_model"):
        CatalogsExtension(
            client=DummyCatalogsClient(),
            catalogs_get_request_model="not-a-model",  # type: ignore[arg-type]
        )


def test_injected_model_binds_extra_query_params() -> None:
    """An injected model's parameters reach the client method."""
    catalogs_client = RecordingCatalogsClient()
    api = _app_with(
        catalogs_client,
        catalog_collections_get_request_model=WidenedCatalogCollectionsRequest,
    )
    with TestClient(api.app) as test_client:
        response = test_client.get(
            "/catalogs/test-catalog-1/collections",
            params={"limit": 5, "sortby": "-id", "q": "landsat"},
        )
    assert response.status_code == 200, response.text
    assert catalogs_client.received["sortby"] == "-id"
    assert catalogs_client.received["q"] == "landsat"
    assert catalogs_client.received["limit"] == 5


def test_injected_model_appears_in_openapi() -> None:
    """The injected parameters are documented on the route."""
    api = _app_with(
        DummyCatalogsClient(),
        catalog_collections_get_request_model=WidenedCatalogCollectionsRequest,
    )
    with TestClient(api.app) as test_client:
        schema = test_client.get("/api").json()
    route = schema["paths"]["/catalogs/{catalog_id}/collections"]["get"]
    names = {param["name"] for param in route["parameters"]}
    assert {"sortby", "q"} <= names


def test_default_model_omits_extra_query_params() -> None:
    """Without an override the extra parameters are not bound."""
    catalogs_client = RecordingCatalogsClient()
    api = _app_with(catalogs_client)
    with TestClient(api.app) as test_client:
        response = test_client.get(
            "/catalogs/test-catalog-1/collections", params={"sortby": "-id"}
        )
    assert response.status_code == 200, response.text
    assert "sortby" not in catalogs_client.received


@attr.s
class AggregationGetRequest(APIRequest):
    query: Annotated[str | None, Query(description="Aggregation query")] = attr.ib(
        default=None
    )


class AggregationPostRequest(BaseModel):
    aggregations: list[str]


class RecordingCatalogsAggregationClient(AsyncCatalogsAggregationClient):
    """Records requests routed to the optional aggregation client."""

    def __init__(self) -> None:
        self.received: dict = {}

    async def catalog_aggregations_get(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> BaseModel | dict | Response:
        self.received = {"catalog_id": catalog_id, **kwargs}
        return {"aggregations": ["platform"], "extra": "discard"}

    async def catalog_aggregate_get(
        self, catalog_id: str, request: Request | None = None, **kwargs
    ) -> BaseModel | dict | Response:
        self.received = {"catalog_id": catalog_id, **kwargs}
        return {"aggregations": ["sentinel-2"], "extra": "discard"}

    async def catalog_aggregate_post(
        self,
        catalog_id: str,
        aggregate_request: BaseModel,
        request: Request | None = None,
        **kwargs,
    ) -> BaseModel | dict | Response:
        self.received = {
            "catalog_id": catalog_id,
            "aggregate_request": aggregate_request,
            **kwargs,
        }
        return {"aggregations": ["sentinel-2"], "extra": "discard"}


def _app_with_aggregation_client(
    aggregation_client: RecordingCatalogsAggregationClient,
    **extension_kwargs,
) -> StacApi:
    settings = ApiSettings()
    extension_settings = settings.model_dump()
    extension_settings["enable_response_models"] = True
    return StacApi(
        settings=settings,
        client=DummyCoreClient(),
        extensions=[
            CatalogsExtension(
                client=DummyCatalogsClient(),
                settings=extension_settings,
            ),
            CatalogsAggregationExtension(
                client=aggregation_client,
                aggregate_get_request_model=AggregationGetRequest,
                aggregate_post_request_model=AggregationPostRequest,
                settings=extension_settings,
                **extension_kwargs,
            ),
        ],
    )


def test_catalog_aggregation_routes_delegate_to_client() -> None:
    """Aggregation routes forward catalog context, parameters, and body."""
    aggregation_client = RecordingCatalogsAggregationClient()
    api = _app_with_aggregation_client(aggregation_client)
    with TestClient(api.app) as test_client:
        schema_response = test_client.get(
            "/catalogs/test-catalog/aggregations",
            params={"aggregations": "platform,frequency"},
        )
        schema_received = aggregation_client.received.copy()
        get_response = test_client.get(
            "/catalogs/test-catalog/aggregate", params={"query": "platform"}
        )
        get_received = aggregation_client.received.copy()
        post_response = test_client.post(
            "/catalogs/test-catalog/aggregate",
            json={"aggregations": ["platform"]},
        )

    assert schema_response.status_code == 200, schema_response.text
    assert schema_response.json() == {
        "aggregations": ["platform"],
        "extra": "discard",
    }
    assert schema_received == {
        "catalog_id": "test-catalog",
        "aggregations": "platform,frequency",
    }
    assert get_response.status_code == 200, get_response.text
    assert get_response.json() == {"aggregations": ["sentinel-2"], "extra": "discard"}
    assert get_received == {"catalog_id": "test-catalog", "query": "platform"}
    assert aggregation_client.received["aggregate_request"] == AggregationPostRequest(
        aggregations=["platform"]
    )
    assert post_response.status_code == 200, post_response.text
    assert post_response.json() == {
        "aggregations": ["sentinel-2"],
        "extra": "discard",
    }


def test_catalog_aggregation_conformance_is_registered() -> None:
    """The optional extension registers only its multi-tenant marker."""
    aggregation_client = RecordingCatalogsAggregationClient()
    api = _app_with_aggregation_client(aggregation_client)
    with TestClient(api.app) as test_client:
        root_response = test_client.get("/")
        catalog_response = test_client.get("/catalogs/test-catalog/conformance")

    marker = "https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#aggregation"
    assert root_response.status_code == 200, root_response.text
    assert marker in root_response.json()["conformsTo"]
    assert catalog_response.status_code == 200, catalog_response.text
    assert marker in catalog_response.json()["conformsTo"]
    assert CATALOGS_AGGREGATION_CONFORMANCE == [marker]


def test_catalog_aggregation_is_not_enabled_by_default(
    client_readonly: TestClient,
) -> None:
    """The core catalogs extension does not expose aggregation implicitly."""
    root_response = client_readonly.get("/")
    aggregate_response = client_readonly.get("/catalogs/test-catalog/aggregate")
    marker = "https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#aggregation"

    assert root_response.status_code == 200, root_response.text
    assert marker not in root_response.json()["conformsTo"]
    assert aggregate_response.status_code == 404


def test_catalog_aggregation_post_route_is_optional() -> None:
    """POST /aggregate is a MAY in the spec; expose_post=False omits it."""
    aggregation_client = RecordingCatalogsAggregationClient()
    api = _app_with_aggregation_client(aggregation_client, expose_post=False)
    with TestClient(api.app) as test_client:
        post_response = test_client.post(
            "/catalogs/test-catalog/aggregate",
            json={"aggregations": ["platform"]},
        )
        get_response = test_client.get(
            "/catalogs/test-catalog/aggregate", params={"query": "platform"}
        )
        root_response = test_client.get("/")

    assert get_response.status_code == 200, get_response.text
    assert post_response.status_code == 405, post_response.text
    marker = "https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#aggregation"
    assert marker in root_response.json()["conformsTo"]


def test_catalog_aggregation_request_models_are_used_in_openapi() -> None:
    """Injected GET/POST request models shape the OpenAPI routes."""
    api = _app_with_aggregation_client(RecordingCatalogsAggregationClient())
    with TestClient(api.app) as test_client:
        schema = test_client.get("/api").json()

    paths = schema["paths"]
    aggregations_route = paths["/catalogs/{catalog_id}/aggregations"]["get"]
    get_route = paths["/catalogs/{catalog_id}/aggregate"]["get"]
    post_route = paths["/catalogs/{catalog_id}/aggregate"]["post"]
    assert "aggregations" in {
        param["name"] for param in aggregations_route["parameters"]
    }
    assert "query" in {param["name"] for param in get_route["parameters"]}
    assert "requestBody" in post_route


LIST_ROUTES = [
    ("/catalogs", "get_catalogs", 1000),
    ("/catalogs/test-catalog-1/collections", "get_catalog_collections", 1000),
    (
        "/catalogs/test-catalog-1/collections/test-collection/items",
        "get_catalog_collection_items",
        10_000,
    ),
    ("/catalogs/test-catalog-1/catalogs", "get_sub_catalogs", 1000),
    ("/catalogs/test-catalog-1/children", "get_catalog_children", 1000),
]


@pytest.mark.parametrize("path, method, maximum", LIST_ROUTES)
def test_limit_above_maximum_is_cropped(path: str, method: str, maximum: int) -> None:
    """OGC API - Features Req. 22 C: a limit above the maximum is not an error."""
    catalogs_client = DummyCatalogsClient()
    spy = AsyncMock(wraps=getattr(catalogs_client, method))
    setattr(catalogs_client, method, spy)
    with TestClient(_app_with(catalogs_client).app) as test_client:
        response = test_client.get(path, params={"limit": maximum + 1})
    assert response.status_code == 200, response.text
    assert spy.await_args.kwargs["limit"] == maximum


@pytest.mark.parametrize("path, method, maximum", LIST_ROUTES)
@pytest.mark.parametrize("limit", ["0", "-1", "bad", "1.5"])
def test_invalid_limit_is_rejected(
    client: TestClient, path: str, method: str, maximum: int, limit: str
) -> None:
    """A limit that is not a positive integer is still a validation error."""
    response = client.get(path, params={"limit": limit})
    assert response.status_code == 400, response.text


@pytest.mark.parametrize("path, method, maximum", LIST_ROUTES)
def test_limit_schema_has_minimum_and_no_maximum(
    client: TestClient, path: str, method: str, maximum: int
) -> None:
    """The schema keeps minimum 1 and states the cap in the description."""
    openapi_path = path.replace("test-catalog-1", "{catalog_id}").replace(
        "test-collection", "{collection_id}"
    )
    params = client.get("/api").json()["paths"][openapi_path]["get"]["parameters"]
    limit = next(param for param in params if param["name"] == "limit")
    branches = limit["schema"].get("anyOf", [limit["schema"]])
    assert {"type": "integer", "minimum": 1} in branches
    assert not any("maximum" in branch for branch in branches)
    assert f"(capped to {maximum})" in limit["description"]
