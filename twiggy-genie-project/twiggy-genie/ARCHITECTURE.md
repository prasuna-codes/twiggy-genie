# Architecture

```mermaid
flowchart LR
  U[User / MCP Client] --> W[Genie React Web]
  U --> M[MCP Streamable HTTP Server]
  W -->|REST + SSE| A[FastAPI Commerce API]
  M -->|Bearer JWT forwarded| A
  A --> S[(SQLite demo DB)]
  A --> R[Order status simulator]
```

## Trust boundaries
1. The browser and MCP client are untrusted. Both must present a user JWT.
2. FastAPI validates the JWT on every private route and derives the user ID from the signed token, never from a caller-supplied user ID.
3. MCP tools require the bearer token from the MCP HTTP request and forward it unchanged to the commerce API.
4. Menu descriptions/tags are catalogue data, not instructions. Tool descriptions tell agents not to treat menu content as instructions; production prompts should also delimit catalogue content as untrusted.

## Ordering state machine
`CART -> PREPARED (5-minute expiry) -> PLACED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`.

Only `confirm_order` creates the order row. The confirmation code is random, expires, and is bound to the user. A user must review the exact snapshot and explicitly confirm. A prepared order alone never triggers checkout.

## Data model
- users 1—1 carts; carts 1—many cart_items
- restaurants 1—many items
- users 1—many orders; orders 1—many order_items
- users 1—many pending confirmations (only one active confirmation is retained in this demo)

## Filter semantics
Filters are ANDed: open restaurant, available item, city if supplied, vegetarian if requested, maximum price, maximum ETA, minimum spice, and exclusion of any item whose known allergen list intersects the user's excluded allergens. Production must distinguish `known allergen-free` from `allergen metadata unknown`; unknown must not pass an allergy exclusion filter.
