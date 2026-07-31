## 2024-07-31 - [Database Overfetching]
**Learning:** Returning SQLAlchemy ORM objects implicitly fetches all columns (even large text/JSON blobs).
**Action:** Always select explicitly only the required columns when retrieving collections where large fields are present and unneeded.
