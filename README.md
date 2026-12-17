<!-- markdownlint-disable MD033 MD041 -->


<p align="left">
  <img src="https://raw.githubusercontent.com/stac-utils/stac-fastapi-elasticsearch-opensearch/refs/heads/main/assets/sfeos.png" width=1000>
</p>

**Jump to:** | [Table of Contents](#table-of-contents) |

  [![Downloads](https://static.pepy.tech/badge/stac-fastapi-catalogs-extension?color=blue)](https://pepy.tech/project/stac-fastapi-catalogs-extension)
   [![PyPI version](https://img.shields.io/pypi/v/stac-fastapi-catalogs-extension.svg?color=blue)](https://pypi.org/project/stac-fastapi-catalogs-extension/)
  [![STAC](https://img.shields.io/badge/STAC-1.1.0-blue.svg)](https://github.com/radiantearth/stac-spec/tree/v1.1.0)


# stac-fastapi multi-tenant virtual catalogs extension

STAC FastAPI extension for multi-tenant, recursive catalog hierarchies.

This package adds a dedicated /catalogs registry and scoped catalog routes so a
single STAC API deployment can serve multiple logical catalog trees. It is
designed for use cases where one API needs tenant-style isolation, curated
views, provider-specific trees, or thematic navigation across shared datasets.

The extension supports poly-hierarchy (multi-parenting), where a collection or
catalog can be linked under multiple catalog paths without duplicating data.
It also supports contextual navigation for scoped routes, preserving UI
breadcrumb behavior while still exposing alternative parents through related
links.

## Implementation status

| Project | Status | Notes |
| --- | --- | --- |
| [stac-fastapi-elasticsearch-opensearch (SFEOS)](https://github.com/stac-utils/stac-fastapi-elasticsearch-opensearch) | Implemented | Active integration target for this extension |
| [stac-fastapi-pgstac](https://github.com/stac-utils/stac-fastapi-pgstac) | Partially implemented | Catalogs and transaction endpoints implemented; scoped search (`AsyncCatalogsSearchClient`) not yet implemented |
| [stac-fastapi-mongo](https://github.com/stac-utils/stac-fastapi-mongo) | Not implemented yet | Planned |

_Last verified: 2026-09-17_

## Table of contents

- [Implementation status](#implementation-status)
- [Specification reference](#specification-reference)
- [Conformance class guidance](#conformance-class-guidance)
- [What this package provides](#what-this-package-provides)
- [Supported projects](#supported-projects)
- [Install](#install)
- [Integrate in a STAC FastAPI deployment](#integrate-in-a-stac-fastapi-deployment)
- [Customizing listing request models](#customizing-listing-request-models)
- [Backend client requirements](#backend-client-requirements)
- [Notes for common deployment repos](#notes-for-common-deployment-repos)
- [Endpoints added by this extension](#endpoints-added-by-this-extension)

## Specification reference

This implementation is aligned with the Multi-Tenant Catalogs extension work in
StacLabs:

- https://github.com/StacLabs/multi-tenant-catalogs

Notable concepts adopted here include:

- Recursive /catalogs endpoint structure
- Optional transaction management plane
- Safety-first unlink semantics (organizational operations are non-destructive)
- Runtime link generation for parent/child/related relationships

## Conformance class guidance

When enabling this extension in your deployment, advertise conformance classes
according to your enabled capabilities:

- Required:
	- https://api.stacspec.org/v1.0.0/core
	- https://api.stacspec.org/v1.0.0/multi-tenant-catalogs
- Recommended:
	- https://api.stacspec.org/v1.0.0/children
	- https://api.stacspec.org/v1.0.0/children#type-filter (required if implementing `?type` filtering on the children endpoint)
- Optional (only if transaction endpoints are enabled):
	- https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/transaction
- Optional (only if scoped search endpoints are enabled):
	- https://api.stacspec.org/v1.0.0/item-search
	- https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/search
- Optional (only if catalog-scoped aggregation endpoints are enabled):
	- https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#aggregation
- Optional (only if binding Collection Search parameters on the scoped
	collections listing):
	- https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#collection-search
	- the upstream `collection-search` classes for each parameter group
		supported (e.g. https://api.stacspec.org/v1.0.0/collection-search)

`CatalogsAggregationExtension` registers the scoped `GET /aggregations`,
`GET /aggregate`, and `POST /aggregate` routes (POST is a MAY in the spec —
set `expose_post=False` to serve only the GET routes). Configure it with an
`AsyncCatalogsAggregationClient`, backend-provided GET and POST request
models, and response models as needed. The backend receives `catalog_id` and
request fields via `**kwargs` (including the `aggregations` parameter on
`GET /aggregations`) and is responsible for applying the descendant scope
and deduplicating collections/items. This extension advertises only the
multi-tenant aggregation marker; the deployment must separately advertise
and implement the upstream STAC Aggregation conformance classes and root
endpoints before enabling the marker — upstream `aggregation#query` and
`aggregation#filter` classes advertised at the root bind their parameter
groups to the scoped endpoints. The backend is also responsible for the spec's
link requirements: `rel="aggregate"` and `rel="aggregations"` links on each
Sub-Catalog landing page (`"method": "POST"` on `rel="aggregate"` only when
POST is exposed) and on scoped collections, pointing to the global
`/collections/{collectionId}` aggregation endpoints.

Operational guidance:

- Read-only/public APIs should not expose POST/PUT/DELETE catalog endpoints and
	should not advertise the transaction conformance class.
- If transactions are enabled, expose and document the management endpoints and
	include the transaction conformance class in conformance responses.
- **Important**: To preserve the poly-hierarchy DAG structure, updates to
	collections SHOULD be performed through scoped routes
	(`/catalogs/{catalogId}/collections/{collectionId}`) rather than the core STAC
	route (`/collections/{collectionId}`). The core route is flat and does not
	maintain parent-child relationships, so updates through that route may not
	properly preserve the hierarchical context.

### Multi-Tenant Security

For multi-tenant deployments where you want to prevent information leakage about
other tenants, use the `hide_alternate_parents` flag:

```python
CatalogsExtension(
    client=catalogs_client,
    hide_alternate_parents=True,  # Disables rel="related" links to alternative parents
)
```

When `hide_alternate_parents=True`, the API will only advertise the single
contextual parent through `rel="parent"` and will not expose alternative parents
via `rel="related"` links. This prevents clients from discovering the names and
structure of other tenants in the system.

## Supported projects

This extension is designed for STAC FastAPI deployment applications and is
currently supported in:

- SFEOS: https://github.com/stac-utils/stac-fastapi-elasticsearch-opensearch
- stac-fastapi-pgstac: https://github.com/stac-utils/stac-fastapi-pgstac
  (scoped search via `AsyncCatalogsSearchClient` not yet implemented)

Planned (not yet implemented):

- stac-fastapi-mongo: https://github.com/stac-utils/stac-fastapi-mongo

It can also be integrated into custom STAC FastAPI deployments that implement
the AsyncBaseCatalogsClient contract.

## What this package provides

- Three STAC FastAPI extension classes:
  - `CatalogsExtension`: Read-only discovery endpoints for catalogs
  - `CatalogsTransactionExtension`: Write operations (POST, PUT, DELETE) for catalog management
  - `CatalogsSearchExtension`: Scoped search endpoints bounded to a catalog's descendant tree
  - `CatalogsAggregationExtension`: Optional scoped aggregation routes; backend clients provide the models and enforce catalog scope
- Request/response models for catalogs, children, and search APIs
- Abstract client contracts: `AsyncBaseCatalogsClient` and `AsyncCatalogsSearchClient`

This package wires routes and validation into your API. Your deployment app is
responsible for providing a concrete client implementation backed by your
database/search stack.

## Install

```bash
pip install stac-fastapi-catalogs-extension
```

## Integrate in a STAC FastAPI deployment

In your deployment app.py (for example in
stac-fastapi-elasticsearch-opensearch), instantiate StacApi with
`CatalogsExtension` and optionally `CatalogsTransactionExtension` and/or
`CatalogsSearchExtension`, passing an implementation of `AsyncBaseCatalogsClient`.

### Read-only deployment (discovery only)

```python
from stac_fastapi.api.app import StacApi
from stac_fastapi.types.config import ApiSettings

from stac_fastapi_catalogs_extension import (
    CatalogsExtension,
    CATALOGS_CORE_CONFORMANCE,
)
from my_project.catalogs_client import CatalogsClient
from my_project.core_client import CoreClient


settings = ApiSettings()

core_client = CoreClient(...)
catalogs_client = CatalogsClient(...)

api = StacApi(
    settings=settings,
    client=core_client,
    extensions=[
        CatalogsExtension(
            client=catalogs_client,
            conformance_classes=list(CATALOGS_CORE_CONFORMANCE),
            settings=settings.model_dump(),
        )
    ],
)

app = api.app
```

### With transaction support (read and write)

```python
from stac_fastapi.api.app import StacApi
from stac_fastapi.types.config import ApiSettings

from stac_fastapi_catalogs_extension import (
    CatalogsExtension,
    CatalogsTransactionExtension,
)
from my_project.catalogs_client import CatalogsClient
from my_project.core_client import CoreClient


settings = ApiSettings()

core_client = CoreClient(...)
catalogs_client = CatalogsClient(...)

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

app = api.app
```

The transaction conformance class is automatically registered when
`CatalogsTransactionExtension` is included.

### With scoped search support

```python
from stac_fastapi.api.app import StacApi
from stac_fastapi.types.config import ApiSettings
from stac_fastapi.types.search import BaseSearchGetRequest, BaseSearchPostRequest

from stac_fastapi_catalogs_extension import (
    CatalogsExtension,
    CatalogsSearchExtension,
    CATALOGS_SEARCH_CONFORMANCE,
)
from my_project.catalogs_client import CatalogsClient
from my_project.core_client import CoreClient


settings = ApiSettings()

core_client = CoreClient(...)
catalogs_client = CatalogsClient(...)

# In a real deployment, these models are generated dynamically by 
# your search extensions (e.g., FilterExtension, SortExtension).
# We pass them to CatalogsSearchExtension so scoped searches inherit them!
get_request_model = BaseSearchGetRequest
post_request_model = BaseSearchPostRequest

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
            search_get_request_model=get_request_model,
            search_post_request_model=post_request_model,
            conformance_classes=list(CATALOGS_SEARCH_CONFORMANCE),
            settings=settings.model_dump(),
        ),
    ],
)

app = api.app
```

The search conformance classes are automatically registered when
`CatalogsSearchExtension` is included. This enables scoped search via:
- `GET /catalogs/{catalog_id}/search` - Query parameter-based search
- `POST /catalogs/{catalog_id}/search` - JSON body-based search

Both endpoints perform recursive tree traversal to search only items in
collections linked to the specified catalog and its descendants.

**Key architectural benefit**: By injecting the dynamic core search request models,
the scoped search endpoints automatically inherit any features added to the global
`/search` endpoint (CQL2 filtering, sorting, field projection, etc.), ensuring
scoped searches are always feature-complete!

### Inheriting Core Search Extensions (Filter, Sort, Fields)

If your core STAC API utilizes extensions that modify the global `/search` endpoint
(such as the `FilterExtension` for CQL2, `SortExtension`, or `FieldsExtension`),
the scoped search endpoints can automatically inherit these exact same capabilities.

By passing the dynamically generated request models from your core API setup into
the `CatalogsSearchExtension`, you guarantee that multi-tenant users have access
to the same advanced querying features inside their sub-catalogs:

```python
# Generate models using your core stac-fastapi extensions
get_request_model = create_get_request_model(core_extensions)
post_request_model = create_post_request_model(core_extensions)

CatalogsSearchExtension(
    search_get_request_model=get_request_model,
    search_post_request_model=post_request_model,
    # ...
)
```

This makes it crystal clear that the scoped search isn't a "second-class citizen"
endpoint—it is functionally identical to the main search!

## Customizing listing request models

Each listing route on `CatalogsExtension` takes its request model from an attribute,
defaulting to the model the route used before:

| Route | Attribute | Default |
|---|---|---|
| `GET /catalogs` | `catalogs_get_request_model` | `CatalogsGetRequest` |
| `GET /catalogs/{catalog_id}/collections` | `catalog_collections_get_request_model` | `CatalogCollectionsRequest` |
| `GET /catalogs/{catalog_id}/collections/{collection_id}/items` | `catalog_collection_items_get_request_model` | `CatalogCollectionItemsRequest` |
| `GET /catalogs/{catalog_id}/catalogs` | `sub_catalogs_get_request_model` | `SubCatalogsRequest` |
| `GET /catalogs/{catalog_id}/children` | `catalog_children_get_request_model` | `CatalogChildrenRequest` |

Override one to add query parameters to a route. For the catalog collections
route the multi-tenant-catalogs specification treats the STAC API Collection
Search parameters (`bbox`, `datetime`, `fields`, `sortby`, `q`,
`filter`/`filter-lang`/`filter-crs`) as an **optional** capability bound
through the
`https://api.stacspec.org/v1.1.0/multi-tenant-catalogs#collection-search`
marker class. The marker is a binding only: each parameter group applies
solely while the corresponding upstream `collection-search` conformance class
is also advertised (e.g. `collection-search` for `bbox`/`datetime`,
`collection-search#sort` for `sortby`, `collection-search#filter` for the
`filter` parameters). The upstream base class MUST be advertised whenever any
group is bound — it also makes `limit` required and presumes the OGC API
Common `simple-query` class (`#filter` likewise presumes a CQL2 class) — and
advertising the upstream classes presumes the deployment also serves
`GET /collections` under Collection Search. Deployments that support these
parameters MUST apply them strictly to the catalog's directly linked
collections (the route is not recursive into descendant catalogs). Compose
them onto the default model with `create_request_model`:

```python
from stac_fastapi.api.models import create_request_model

from stac_fastapi_catalogs_extension import (
    CatalogCollectionsRequest,
    CatalogsExtension,
)

catalog_collections_model = create_request_model(
    model_name="CatalogCollectionsGetRequest",
    base_model=CatalogCollectionsRequest,
    extensions=[fields_extension, sort_extension, filter_extension, free_text_extension],
    # mixin supplying the Collection Search Basics (bbox, datetime, limit)
    mixins=[collection_search_basics_model],
    request_type="GET",
)

CatalogsExtension(
    client=catalogs_client,
    catalog_collections_get_request_model=catalog_collections_model,
)
```

`collection_search_basics_model` can be any request model supplying `bbox`,
`datetime`, and `limit` query parameters — for example stac-fastapi's
`BaseCollectionSearchGetRequest` where the deployment provides it, or an
equivalent model defined in your app. FastAPI binds and validates the
parameters, and they reach your client method
through `**kwargs`. Passing the same extension list to `StacApi` gives
`GET /collections` and `GET /catalogs/{catalog_id}/collections` matching parameters.
Deployments that do not want these parameters keep the default
`CatalogCollectionsRequest` (or compose a smaller extension list) and then
MUST NOT advertise the `multi-tenant-catalogs#collection-search` marker
class — upstream `collection-search` classes may still be advertised at the
root for `GET /collections`, and `limit`/`token` remain plain pagination
primitives of the route either way; the marker alone binds no parameters.
When binding the Collection Search Basics (`bbox`, `datetime`, `limit`),
register the bundled constant:

```python
from stac_fastapi_catalogs_extension import (
    CATALOGS_COLLECTION_SEARCH_CONFORMANCE,
    CATALOGS_CORE_CONFORMANCE,
    CatalogsExtension,
)

CatalogsExtension(
    client=catalogs_client,
    catalog_collections_get_request_model=catalog_collections_model,
    conformance_classes=[*CATALOGS_CORE_CONFORMANCE, *CATALOGS_COLLECTION_SEARCH_CONFORMANCE],
)
```

`CATALOGS_COLLECTION_SEARCH_CONFORMANCE` bundles the marker class with the
upstream `collection-search` base class and the `simple-query` class it
presumes. Deployments binding further parameter groups advertise the
corresponding upstream classes (e.g. `collection-search#sort`,
`collection-search#filter` plus a CQL2 class) alongside it. Binding
`#filter` or `#sortables` also requires the scoped listing's `links` to
carry a `queryables`/`sortables` link (`application/schema+json`) pointing
at a corresponding endpoint — the spec recommends
`/catalogs/{catalog_id}/collection-queryables` and
`/catalogs/{catalog_id}/collection-sortables`; the extension does not
generate these links, so the deployment must supply them. Advertising the
conformance classes for a composed model is the deployment's
responsibility, as it already is on `StacApi`.

## Backend client requirements

Your CatalogsClient should subclass AsyncBaseCatalogsClient and implement the
required async methods, including:

- get_catalogs
- get_catalog
- create_catalog
- update_catalog
- delete_catalog
- get_catalog_collections
- create_catalog_collection
- get_catalog_collection
- update_catalog_collection
- unlink_catalog_collection
- get_catalog_collection_items
- get_catalog_collection_item
- get_sub_catalogs
- create_sub_catalog
- unlink_sub_catalog
- get_catalog_children
- get_catalog_conformance
- get_catalog_queryables

Note: `create_catalog_collection` and `create_sub_catalog` default to `201 Created`.
When linking an existing resource (an `ObjectUri` payload), return a `Response` with
status `200 OK`, as the specification requires; the extension has no persistence and
cannot tell the two cases apart itself.

Note: per STAC API - Children v1.0.0, the `get_catalog_children` response
`links` array MUST include `root`, `parent`, and `self` link relations, and
each entity in `children` MUST include a `self` link to its canonical location.
The `Children` response model validates these requirements and will raise an
error if they are missing.

If you are supporting Scoped Search, your client must also subclass
`AsyncCatalogsSearchClient` and implement:

- `get_all_descendant_collections`
- `catalog_search_get`
- `catalog_search_post`

## Notes for common deployment repos

### stac-fastapi-elasticsearch-opensearch style deployment

- Build a catalogs client that reads/writes catalog links and hierarchy metadata
  from your OpenSearch/Elasticsearch index strategy.
- Reuse your existing core client for global /collections and /search routes.
- Add CatalogsExtension to the extensions list in app.py as shown above.

### stac-fastapi-pgstac style deployment

- Build a catalogs client that maps these methods to SQL functions or pgstac
  tables/views that represent catalog hierarchy and scoped membership.
- Keep link generation contextual for scoped routes
  (/catalogs/{id}/collections/{collection_id}) so UI breadcrumb navigation stays
  correct.
- Add CatalogsExtension to the extensions list in app.py as shown above.

## Endpoints added by this extension

### CatalogsExtension (read-only discovery)

- GET /catalogs
- GET /catalogs/{catalog_id}
- GET /catalogs/{catalog_id}/collections
- GET /catalogs/{catalog_id}/collections/{collection_id}
- GET /catalogs/{catalog_id}/collections/{collection_id}/items
- GET /catalogs/{catalog_id}/collections/{collection_id}/items/{item_id}
- GET /catalogs/{catalog_id}/catalogs
- GET /catalogs/{catalog_id}/children
- GET /catalogs/{catalog_id}/conformance
- GET /catalogs/{catalog_id}/queryables

### CatalogsTransactionExtension (write operations)

When CatalogsTransactionExtension is enabled, the following additional endpoints
are available for catalog and collection management:

- POST /catalogs
- PUT /catalogs/{catalog_id}
- DELETE /catalogs/{catalog_id}
- POST /catalogs/{catalog_id}/collections
- PUT /catalogs/{catalog_id}/collections/{collection_id}
- DELETE /catalogs/{catalog_id}/collections/{collection_id}
- POST /catalogs/{catalog_id}/catalogs
- DELETE /catalogs/{catalog_id}/catalogs/{sub_catalog_id}

### CatalogsSearchExtension (scoped search)

When CatalogsSearchExtension is enabled, the following additional endpoints
are available for searching items within a catalog's descendant tree:

- GET /catalogs/{catalog_id}/search
- POST /catalogs/{catalog_id}/search

These endpoints perform recursive tree traversal to search only items in
collections linked to the specified catalog and its descendants. They automatically
inherit any features from the global `/search` endpoint (CQL2 filtering, sorting,
field projection, etc.).

