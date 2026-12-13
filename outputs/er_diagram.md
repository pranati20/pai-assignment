# Entity-Relationship Diagram

Derived from `outputs/schema.sql`. Renders on GitHub or any Mermaid viewer.

```mermaid
erDiagram
    MEMBERS ||--o{ TRANSACTIONS : "makes (ON DELETE CASCADE)"
    TRANSACTIONS ||--|{ BASKET_ITEMS : "contains (ON DELETE CASCADE)"
    ITEMS ||--o{ BASKET_ITEMS : "appears in"

    MEMBERS {
        INTEGER member_id PK "Member_number from CSV"
    }
    ITEMS {
        INTEGER item_id PK "AUTOINCREMENT"
        TEXT item_name UK "NOT NULL"
    }
    TRANSACTIONS {
        INTEGER transaction_id PK "AUTOINCREMENT"
        TEXT basket_code UK "e.g. 1808_20150721"
        INTEGER member_id FK "NOT NULL"
        TEXT transaction_date "valid date; UNIQUE with member_id"
    }
    BASKET_ITEMS {
        INTEGER basket_item_id PK "AUTOINCREMENT"
        INTEGER transaction_id FK "NOT NULL"
        INTEGER item_id FK "NOT NULL; UNIQUE with transaction_id"
        INTEGER quantity "NOT NULL, >= 1, default 1"
    }
```

- `members` 1 — N `transactions`: one member has many baskets.
- `transactions` 1 — N `basket_items`: one basket has many lines.
- `items` 1 — N `basket_items`: one item appears in many baskets.
- `basket_items` is the junction table resolving the many-to-many between transactions and items.
- Constraints: `UNIQUE(member_id, transaction_date)`, `UNIQUE(transaction_id, item_id)`.
- View `v_basket_lines` joins all four tables back into flat basket lines.
- Indexes: `idx_transactions_member (member_id)`, `idx_transactions_date (transaction_date)`, `idx_basket_items_item (item_id)`.
- Foreign keys are enforced (`PRAGMA foreign_keys = ON`); an item that is still used in a basket cannot be deleted.
