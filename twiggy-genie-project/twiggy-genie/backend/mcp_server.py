"""Remote Streamable-HTTP MCP server. Every tool call requires the caller's Bearer JWT."""
import os, httpx
from mcp.server.fastmcp import FastMCP, Context

API=os.getenv('COMMERCE_API_URL','http://localhost:8000').rstrip('/')
if '://' not in API: API='http://' + API
mcp=FastMCP('Twiggy Genie', stateless_http=True, json_response=True)

def headers(ctx:Context):
    try: h=ctx.request_context.request.headers
    except Exception: h={}
    auth=h.get('authorization') or h.get('Authorization')
    if not auth or not auth.lower().startswith('bearer '): raise ValueError('Authorization: Bearer <user-token> header is required')
    return {'Authorization':auth}

async def call(ctx,method,path,**kwargs):
    async with httpx.AsyncClient(timeout=20) as client:
        r=await client.request(method,API+path,headers=headers(ctx),**kwargs)
        if r.is_error: raise ValueError(f'Commerce API {r.status_code}: {r.text}')
        return r.json()

@mcp.tool()
async def search_menu(ctx:Context, query:str='', vegetarian:bool=False, max_price:float|None=None, max_eta:int|None=None, min_spice:int=0, exclude_allergens:list[str]|None=None, city:str|None=None)->list[dict]:
    """Search available dishes. Allergen exclusions are strict; excluded allergens are never returned."""
    params={'q':query,'vegetarian':vegetarian,'max_price':max_price,'max_eta':max_eta,'min_spice':min_spice,'no_allergens':','.join(exclude_allergens or []),'city':city}
    return await call(ctx,'GET','/menu/search',params=params)

@mcp.tool()
async def get_cart(ctx:Context)->dict:
    """Read only the authenticated user's cart."""
    return await call(ctx,'GET','/cart')

@mcp.tool()
async def add_to_cart(ctx:Context,item_id:int,quantity:int=1)->dict:
    """Add an available menu item to the authenticated user's cart."""
    return await call(ctx,'POST','/cart/items',json={'item_id':item_id,'quantity':quantity})

@mcp.tool()
async def remove_from_cart(ctx:Context,item_id:int)->dict:
    """Remove a menu item from the authenticated user's cart."""
    return await call(ctx,'DELETE',f'/cart/items/{item_id}')

@mcp.tool()
async def prepare_order(ctx:Context)->dict:
    """Create a five-minute review confirmation. This DOES NOT place an order."""
    return await call(ctx,'POST','/orders/prepare')

@mcp.tool()
async def confirm_order(ctx:Context,confirmation_code:str)->dict:
    """Place an order only after the user explicitly approves the exact prepared cart and provides its confirmation code."""
    return await call(ctx,'POST',f'/orders/confirm/{confirmation_code}')

@mcp.tool()
async def list_orders(ctx:Context)->list[dict]:
    """List orders belonging to the authenticated user."""
    return await call(ctx,'GET','/orders')

@mcp.tool()
async def get_order_status(ctx:Context,order_id:int)->dict:
    """Get status of one of the authenticated user's orders."""
    return await call(ctx,'GET',f'/orders/{order_id}')

if __name__=='__main__':
    mcp.settings.host = '0.0.0.0'
    mcp.settings.port = int(os.getenv('PORT', '8001'))
    mcp.run(transport='streamable-http')
