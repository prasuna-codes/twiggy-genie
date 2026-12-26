# Twiggy Genie — AI food ordering over MCP

A three-part project: **Twiggy Commerce API**, a remote **Streamable HTTP MCP server**, and a **Genie React web app**. The demo includes user-scoped carts/orders, strict vegetarian/allergen filters, budget/ETA/spice filtering, closed-restaurant checks, an expiring order-review confirmation, and order-status simulation.

> Dataset note: the supplied dataset download URL was not reachable from this build environment. The app therefore includes a small clearly-labelled demo catalogue. Replace it with the official dataset before submission. The expected normalized JSON format is shown in `data/restaurants.example.json`.

## Stack
- Python 3.11, FastAPI, SQLite, JWT, bcrypt
- MCP Python SDK (`FastMCP`) over Streamable HTTP at `/mcp`
- React + Vite

## Run locally

### 1. Commerce API
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Set a real JWT secret before using outside local development
uvicorn app:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 2. MCP server (second terminal)
```bash
cd backend
# Windows PowerShell: $env:COMMERCE_API_URL="http://localhost:8000"
# macOS/Linux: export COMMERCE_API_URL=http://localhost:8000
python mcp_server.py
```
MCP endpoint: http://localhost:8000/mcp (FastMCP Streamable HTTP). Configure your MCP client to send `Authorization: Bearer <JWT>` on MCP requests. First register/login through `/auth/register` or `/auth/login` to obtain the user token. The MCP tools are `search_menu`, `get_cart`, `add_to_cart`, `remove_from_cart`, `prepare_order`, `confirm_order`, `list_orders`, and `get_order_status`.

### 3. Web app (third terminal)
```bash
cd frontend
npm install
# Windows PowerShell: $env:VITE_API_URL="http://localhost:8000"
# macOS/Linux: export VITE_API_URL=http://localhost:8000
npm run dev
```
Open the URL printed by Vite.

## Load the official dataset
Convert the supplied archive to `data/restaurants.json` using the normalized shape below (copy `data/restaurants.example.json` as a template). Set `DATASET_FILE` to an alternate path if needed. On first startup the API seeds SQLite from that file. To reseed after changing the file, stop the API and remove the local `backend/twiggy.db` file. In production, run a one-time migration/seed rather than deleting the persistent database.

```json
[{
  "name": "Restaurant name", "city": "Bengaluru", "is_open": true,
  "avg_eta": 25, "rating": 4.5,
  "items": [{
    "name": "Dish", "description": "Description", "price": 199,
    "is_veg": true, "spice_level": 2,
    "allergens": ["peanut", "dairy"], "tags": ["spicy"], "available": true
  }]
}]
```

**Important data quality rule:** allergens must be explicit arrays of canonical lowercase names. Do not infer allergen absence from missing text. If the source data does not specify allergen information, omit the `allergens` field; the importer marks that row as unknown and excludes it whenever an allergy constraint is active. An explicit empty array means verified no listed allergens.

## Deploy
The root `render.yaml` is a Render Blueprint for three services. Push this folder to a GitHub repository, then in Render choose **New → Blueprint** and select the repository. After deploy:
1. Copy the Commerce API public URL into the frontend `VITE_API_URL` setting if the Blueprint does not resolve it automatically.
2. Set `COMMERCE_API_URL` on the MCP service to the Commerce API internal URL (include `https://` only for public routing; internal host is preferred).
3. Confirm `/health`, `/docs`, and `/mcp` are reachable.
4. Configure the MCP client with the MCP URL and a JWT obtained from the API.

For GitHub Pages: this is a full-stack app and cannot run entirely on GitHub Pages. Host the API and MCP server on Render (or another Python host), and use Vercel/Netlify/Render Static Site for the React frontend. GitHub Pages alone can host only the static frontend.

## Security and ordering behaviour
- Passwords are bcrypt-hashed; API requests use signed, expiring JWTs.
- Cart, pending confirmation, and order queries are scoped to the authenticated user.
- A prepared order is not a placed order. `prepare_order` returns a short-lived, user-bound confirmation code; `confirm_order` requires that exact code and user token.
- MCP tools use the request's bearer token and forward it to the commerce API. Never hardcode a shared user token in the MCP server.
- Restaurant closed status is checked at add-to-cart and prepare-order time.

## Evals and tests
```bash
cd backend
pip install requests
python evaluate.py
```
This reports a small reproducible API smoke-eval. It is not an official hidden-test score. Add fixtures from the provided evaluation tasks and test adversarial menu text, cross-user access, expired confirmations, mixed-restaurant carts, unknown allergens, and exact budget boundaries before claiming full correctness.

## Known limitations to finish before final submission
- The chat UI currently uses a deterministic fallback intent parser rather than an LLM; it supports simple discovery and streams tokens, while the MCP tools are independently usable by external assistants. Add an LLM provider adapter if the event brief requires model-driven multi-turn reasoning.
- SQLite is suitable for a demo; use PostgreSQL for production multi-instance deployment.
- The included sample menu is not the official dataset. Replace it before final evaluation.
- Add automated tests, rate limiting, HTTPS-only deployment, secret rotation, and unknown-allergen handling before production use.
