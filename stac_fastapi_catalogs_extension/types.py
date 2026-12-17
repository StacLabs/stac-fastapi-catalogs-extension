"""Catalogs extension types."""

from typing import Literal

import attr
from fastapi import Body, Path, Query
from pydantic import AfterValidator, BaseModel, Field, model_validator
from stac_fastapi.types.search import APIRequest, _bbox_converter
from stac_pydantic.catalog import Catalog
from stac_pydantic.collection import Collection
from stac_pydantic.links import Links
from stac_pydantic.shared import BBox, StacBaseModel
from typing_extensions import Annotated


class ObjectUri(BaseModel):
    """Simple model for linking existing resources by ID.

    Used for Mode B (Linking) operations where only the ID is provided
    to reference an existing catalog or collection.
    """

    id: str


# --- Uri Request Models for create_async_endpoint factory ---


CatalogsLimit = Annotated[int, Field(ge=1), AfterValidator(lambda v: min(v, 1000))]
ItemsLimit = Annotated[int, Field(ge=1), AfterValidator(lambda v: min(v, 10_000))]


@attr.s
class CatalogsUri(APIRequest):
    """Base for catalog-specific endpoints."""

    catalog_id: Annotated[str, Path(description="Catalog ID")] = attr.ib()


@attr.s
class CatalogsGetRequest(APIRequest):
    """Parameters for the root /catalogs endpoint."""

    limit: Annotated[
        CatalogsLimit | None,
        Query(description="Maximum number of catalogs to return (capped to 1000)"),
    ] = attr.ib(default=10)
    token: Annotated[str | None, Query(description="Pagination token")] = attr.ib(
        default=None
    )


@attr.s
class CatalogCollectionUri(CatalogsUri):
    """Combines catalog_id and collection_id."""

    collection_id: Annotated[str, Path(description="Collection ID")] = attr.ib()


@attr.s
class CatalogCollectionItemUri(CatalogCollectionUri):
    """Combines catalog_id, collection_id, and item_id."""

    item_id: Annotated[str, Path(description="Item ID")] = attr.ib()


@attr.s
class CatalogCollectionsRequest(CatalogsUri):
    """Parameters for /catalogs/{catalog_id}/collections endpoint.

    ``limit`` and ``token`` are pagination primitives the route may accept
    regardless of the ``multi-tenant-catalogs#collection-search`` marker
    class. Collection Search parameters (``bbox``, ``datetime``, ``q``,
    ``filter``/``filter-lang``/``filter-crs``, ``sortby``, ``fields``) require
    a wider model composed with
    ``stac_fastapi.api.models.create_request_model``.
    """

    limit: Annotated[
        CatalogsLimit | None,
        Query(description="Maximum number of collections to return (capped to 1000)"),
    ] = attr.ib(default=10)
    token: Annotated[str | None, Query(description="Pagination token")] = attr.ib(
        default=None
    )


@attr.s
class CatalogCollectionItemsRequest(CatalogCollectionUri):
    """Parameters for /catalogs/{catalog_id}/collections/{collection_id}/items."""

    bbox: Annotated[
        BBox | None,
        Query(description="Bounding box to filter items [minx, miny, maxx, maxy]"),
    ] = attr.ib(
        default=None,
        converter=lambda x: _bbox_converter(x) if x is not None else None,
    )
    datetime: Annotated[
        str | None, Query(description="Datetime to filter items")
    ] = attr.ib(default=None)
    limit: Annotated[
        ItemsLimit | None,
        Query(description="Maximum number of items to return (capped to 10000)"),
    ] = attr.ib(default=10)
    token: Annotated[str | None, Query(description="Pagination token")] = attr.ib(
        default=None
    )


@attr.s
class SubCatalogsRequest(CatalogsUri):
    """Parameters for /catalogs/{catalog_id}/catalogs."""

    limit: Annotated[
        CatalogsLimit | None,
        Query(description="Maximum number of sub-catalogs to return (capped to 1000)"),
    ] = attr.ib(default=10)
    token: Annotated[str | None, Query(description="Pagination token")] = attr.ib(
        default=None
    )


@attr.s
class CatalogAggregationsGetRequest(CatalogsUri):
    """Parameters for /catalogs/{catalog_id}/aggregations.

    The upstream STAC API - Aggregation endpoint returns only the named
    aggregations requested via ``aggregations`` by default.
    """

    aggregations: Annotated[
        str | None,
        Query(description="Comma-separated aggregation names to describe"),
    ] = attr.ib(default=None)


@attr.s
class CatalogChildrenRequest(CatalogsUri):
    """Parameters for /catalogs/{catalog_id}/children."""

    limit: Annotated[
        CatalogsLimit | None,
        Query(description="Maximum number of children to return (capped to 1000)"),
    ] = attr.ib(default=10)
    token: Annotated[str | None, Query(description="Pagination token")] = attr.ib(
        default=None
    )
    type: Annotated[
        Literal["Catalog", "Collection"] | None,
        Query(description="Filter by resource type"),
    ] = attr.ib(default=None)


# --- Request Models with Body for Transaction Endpoints ---


@attr.s
class CreateCatalogRequest(APIRequest):
    """Create catalog with body."""

    catalog: Annotated[Catalog, Body()] = attr.ib(default=None)


@attr.s
class UpdateCatalogRequest(CatalogsUri):
    """Update catalog with body."""

    catalog: Annotated[Catalog, Body()] = attr.ib(default=None)


@attr.s
class CreateCatalogCollectionRequest(CatalogsUri):
    """Create catalog collection with body."""

    collection: Annotated[Collection | ObjectUri, Body()] = attr.ib(default=None)


@attr.s
class UpdateCatalogCollectionRequest(CatalogCollectionUri):
    """Update catalog collection with body."""

    collection: Annotated[Collection, Body()] = attr.ib(default=None)


@attr.s
class CreateSubCatalogRequest(CatalogsUri):
    """Create sub-catalog with body."""

    catalog: Annotated[Catalog | ObjectUri, Body()] = attr.ib(default=None)


@attr.s
class UnlinkSubCatalogRequest(CatalogsUri):
    """Unlink sub-catalog request."""

    sub_catalog_id: Annotated[str, Path(description="Sub-Catalog ID")] = attr.ib()


class Catalogs(StacBaseModel):
    """Catalogs endpoint response."""

    catalogs: list[Catalog]
    links: Links
    numberMatched: int | None = None
    numberReturned: int | None = None


class Children(StacBaseModel):
    """Children endpoint response.

    Returns a mixed list of Catalogs and Collections as children.

    Per STAC API - Children v1.0.0, the response ``links`` array MUST include
    ``root``, ``parent``, and ``self`` link relations, and each entity in
    ``children`` MUST be a valid Catalog or Collection containing a ``self``
    link to its canonical location.
    """

    children: list[Catalog | Collection]
    links: Links
    numberMatched: int | None = None
    numberReturned: int | None = None

    @model_validator(mode="after")
    def validate_required_links(self) -> "Children":
        """Enforce STAC API - Children v1.0.0 required link relations."""
        required = {"root", "parent", "self"}
        missing = required - {link.rel for link in self.links.root}
        if missing:
            raise ValueError(
                "Children endpoint response 'links' is missing required "
                f"link relation(s): {sorted(missing)}"
            )
        for child in self.children:
            child_rels = (
                {link.rel for link in child.links.root} if child.links else set()
            )
            if "self" not in child_rels:
                raise ValueError(
                    f"Child entity '{child.id}' is missing the required "
                    "rel='self' link"
                )
        return self
