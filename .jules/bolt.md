
## $(date +%Y-%m-%d) - [SQLAlchemy Column Projection]
**Learning:** Returning full ORM models via `select(Model)` loads all columns, including massive TEXT/JSON blobs, causing massive memory allocations and string deserialization overhead when returning lists.
**Action:** When querying for lists or specific sub-fields, strictly use column projection (`select(Model.id, Model.name)`) and iterate over `Row` objects (`result.all()`) instead of loading full `Model` instances (`result.scalars().all()`).
