## 2023-10-25 - [SQLAlchemy AsyncSession Projection Over Defer]
**Learning:** When optimizing SQLAlchemy queries in async sessions to avoid loading large columns (TEXT/JSON), prefer explicit column projection (e.g., `select(Model.id, Model.name)`) over `defer()` to avoid `MissingGreenletException` and memory overhead. Iterate over the `Row` objects with `result.all()` instead of `result.scalars().all()`.
**Action:** Use explicit column projections when returning lists of models if you don't need all the data, especially TEXT/JSON columns.
