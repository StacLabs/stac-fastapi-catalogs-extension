# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](http://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [v1.2.0] - 2026-12-17

### Added
- Added the optional `CatalogsAggregationExtension` and `AsyncCatalogsAggregationClient` for catalog-scoped aggregation schema, GET, and POST routes (POST is optional — `expose_post=False` serves only the GET routes). Backends inject request/response models, receive `catalog_id` plus request fields (including `aggregations` on the schema route) via `**kwargs`, and apply descendant scoping; the extension advertises only the `multi-tenant-catalogs#aggregation` marker.

### Fixed
- Updated the `multi-tenant-catalogs#collection-search` and `multi-tenant-catalogs#aggregation` marker URIs to `v1.1.0`, the multi-tenant-catalogs spec release that defines them; `v1.0.0` classes (`multi-tenant-catalogs`, `/search`, `/transaction`) are unchanged.

## [v1.1.0] - 2026-11-18

### Added
- Documented that `GET /catalogs/{catalog_id}/collections` may bind the STAC API Collection Search parameters (`bbox`, `datetime`, `fields`, `sortby`, `q`, `filter`/`filter-lang`/`filter-crs`) as an optional capability through the `https://api.stacspec.org/v1.0.0/multi-tenant-catalogs#collection-search` marker class; added the `CATALOGS_COLLECTION_SEARCH_CONFORMANCE` constant (`multi-tenant-catalogs#collection-search` + `collection-search` + the `simple-query` class the base presumes) for deployments that advertise it.

### Updated

### Changed

### Removed

### Fixed

- `GET /catalogs`, `/catalogs/{catalog_id}/collections`, `/catalogs/{catalog_id}/catalogs`
  and `/catalogs/{catalog_id}/children` now crop a `limit` above 1000 to 1000, and
  `/catalogs/{catalog_id}/collections/{collection_id}/items` crops one above 10000 to
  10000, instead of rejecting it, as OGC API - Features Req. 22 C requires.
- `POST /catalogs/{catalog_id}/collections` and `POST /catalogs/{catalog_id}/catalogs`
  now document `200 OK` for linking an existing resource alongside `201 Created` for
  creating a new one, as the Multi-Tenant Catalogs specification requires. The
  `create_catalog_collection` / `create_sub_catalog` client docstrings state that a link
  must return a `Response` with status `200`; the route default stays `201`.

## [v1.0.0] - 2026-09-17

### Added

- Injectable request models on `CatalogsExtension`, so a deployment can add query
  parameters to a catalog-scoped listing. Each listing route reads its model from an
  attribute (`catalogs_get_request_model`, `catalog_collections_get_request_model`,
  `catalog_collection_items_get_request_model`, `sub_catalogs_get_request_model`,
  `catalog_children_get_request_model`), defaulting to the class the route used before.
- `__attrs_post_init__` validation on `CatalogsExtension` requiring each injected
  request model to subclass the route's default model, raising `TypeError` for
  misconfigured models that would drop path parameters like `catalog_id`.
- Exported `CatalogCollectionsRequest` and `UpdateCatalogCollectionRequest` from the
  package root.

### Changed

- Updated conformance class URIs to v1.0.0 following the Multi-Tenant Catalogs
  and Children extension releases:
  - https://api.stacspec.org/v1.0.0/multi-tenant-catalogs
  - https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/transaction
  - https://api.stacspec.org/v1.0.0/multi-tenant-catalogs/search
  - https://api.stacspec.org/v1.0.0/children
  - https://api.stacspec.org/v1.0.0/children#type-filter

### Breaking

- The `Children` response model now enforces STAC API - Children v1.0.0 link
  requirements: the response `links` array must include `root`, `parent`, and
  `self` relations, and each entity in `children` must include a `self` link.
  Backends constructing `Children` responses without these links will now get a
  validation error.

### Fixed

- Corrected the README implementation status table: stac-fastapi-pgstac
  implements the catalogs and transaction endpoints but does not yet implement
  scoped search (`AsyncCatalogsSearchClient`). [#19](https://github.com/StacLabs/stac-fastapi-catalogs-extension/issues/19)
- Pinned `pydantic>=2.4.1` to match the v2-only `model_validator` usage in
  `types.py` and the floor already required by `stac-pydantic`.

## [v0.5.0] - 2026-06-16

### Added

- `CatalogsSearchExtension` class for scoped search endpoints:
  - `GET /catalogs/{catalog_id}/search` - Query parameter-based scoped search
  - `POST /catalogs/{catalog_id}/search` - JSON body-based scoped search
- `get_all_descendant_collections()` abstract method to `AsyncCatalogsSearchClient` for
  recursive tree traversal (DAG crawl) to support scoped search
- `catalog_search_get()` and `catalog_search_post()` abstract methods for implementing
  scoped search in backend clients
- `AsyncCatalogsSearchClient` and `BaseCatalogsSearchClient` interfaces for optional
  scoped search support (respects Interface Segregation Principle)
- `CATALOGS_SEARCH_CONFORMANCE` conformance classes for search endpoints
- Dynamic request model injection for scoped search (automatically inherits core search features)

### Removed

- Removed httpx from main dependencies (moved to dev dependencies)

### Updated

- Updated the Multi-Tenant Catalogs specification version from rc.1 to rc.2

## [v0.4.0] - 2026-06-08

### Added

- `hide_alternate_parents` configuration flag to optionally disable advertising
  alternative parents in poly-hierarchy via `rel="related"` links. Useful for
  multi-tenant deployments to prevent information leakage about other tenants. [#14](https://github.com/StacLabs/stac-fastapi-catalogs-extension/pull/14)

## [v0.3.0] - 2026-05-20

### Added

- `update_catalog_collection` method and PUT /catalogs/{catalog_id}/collections/{collection_id} endpoint for updating collection metadata within a catalog context

### Changed

- Updated conformance class URIs from beta.4 to rc.1:
  - https://api.stacspec.org/v1.0.0-rc.1/multi-tenant-catalogs
  - https://api.stacspec.org/v1.0.0-rc.1/multi-tenant-catalogs/transaction

## [v0.2.0] - 2026-05-02

### Added

- Split Catalogs extension into two classes:
  - `CatalogsExtension`: Read-only discovery endpoints
  - `CatalogsTransactionExtension`: Write operations (POST, PUT, DELETE)
- Dynamic conformance class registration via `app.state` for seamless extension composition

### Changed

- **BREAKING**: `CatalogsExtension` no longer accepts `enable_transactions` parameter. Use `CatalogsTransactionExtension` separately for write operations.
- Conformance classes are now explicitly passed during initialization, following standard STAC FastAPI extension patterns.

### Fixed

- Pinned `httpx<0.28` to prevent URL parsing breaking changes in httpx 0.28.0+

## [v0.1.3] - 2026-04-10

### Updated

- Added dependabot configuration

### Fixed

- Fixed router prefix issue

## [v0.1.2] - 2026-03-23

### Updated

- Added token, limit params to get_catalog_collections

## [v0.1.1] - 2026-03-23

### Fixed

- Fixed project name

## [v0.1.0] - 2026-03-22

### Added

- Initial release of the STAC FastAPI multi-tenant catalogs extension package.
- `CatalogsExtension` route registration for discovery and optional transaction
	endpoints.
- Core request/response models and types for catalogs and children APIs.
- Abstract client contract via `AsyncBaseCatalogsClient`.
- Test suite for extension routes and behavior.
- Packaging via `pyproject.toml` and local developer `Makefile` targets.
- GitHub workflows:
	- CI on pull requests and pushes to `main`.
	- PyPI publish workflow scoped to this repository and version tags.

### Changed

- README expanded with integration guidance, conformance class notes, support
	status table, and implementation references.

### Fixed

- `isort` and `black` hook configuration conflict resolved by aligning isort
	with the Black profile.


[Unreleased]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v1.2.0...main
[v1.2.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v1.1.0...v1.2.0
[v1.1.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v1.0.0...v1.1.0
[v1.0.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.5.0...v1.0.0
[v0.5.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.4.0...v0.5.0
[v0.4.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.3.0...v0.4.0
[v0.3.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.2.0...v0.3.0
[v0.2.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.1.2...v0.2.0
[v0.1.2]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.1.1...v0.1.2
[v0.1.1]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/compare/v0.1.0...v0.1.1
[v0.1.0]: https://github.com/StacLabs/stac-fastapi-catalogs-extension/releases/tag/v0.1.0
