import json, secrets, time, re, asyncio
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr
from db import conn, init_db
from seed import seed
from security import hash_password, verify_password, make_token, current_user

app=FastAPI(title='Twiggy Commerce API',version='1.0.0')
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_credentials=False,allow_methods=['*'],allow_headers=['*'])
@app.on_event('startup')
def startup(): init_db(); seed()
class AuthIn(BaseModel): email:str; password:str
class AddIn(BaseModel): item_id:int; quantity:int=1
class ChatIn(BaseModel): message:str

def canonical_allergen(value):
    value=value.strip().lower()
    aliases={'peanuts':'peanut','groundnut':'peanut','groundnuts':'peanut','tree nuts':'tree_nut','almonds':'almond','walnuts':'walnut','cashews':'cashew','milk':'dairy','eggs':'egg','shellfish':'shellfish'}
    return aliases.get(value, value[:-1] if value.endswith('s') and len(value)>3 else value)

def cart_for(c,uid):
    row=c.execute('SELECT id FROM carts WHERE user_id=?',(uid,)).fetchone()
    if row:return row['id']
    return c.execute('INSERT INTO carts(user_id) VALUES(?)',(uid,)).lastrowid

def cart_data(c,uid):
    row=c.execute('''SELECT ci.item_id,ci.quantity,i.name,i.price,i.is_veg,i.allergens,r.name restaurant FROM carts ca JOIN cart_items ci ON ci.cart_id=ca.id JOIN items i ON i.id=ci.item_id JOIN restaurants r ON r.id=i.restaurant_id WHERE ca.user_id=?''',(uid,)).fetchall()
    items=[dict(x) for x in row]; return {'items':items,'total':round(sum(x['price']*x['quantity'] for x in items),2)}

@app.get('/health')
def health(): return {'ok':True,'service':'twiggy-commerce'}
@app.post('/auth/register')
def register(x:AuthIn):
    if len(x.password)<8: raise HTTPException(400,'Password must be at least 8 characters')
    try:
        with conn() as c:
            uid=c.execute('INSERT INTO users(email,password_hash) VALUES(?,?)',(x.email.lower(),hash_password(x.password))).lastrowid;c.commit()
    except Exception: raise HTTPException(409,'Email already registered')
    return {'access_token':make_token(uid),'token_type':'bearer'}
@app.post('/auth/login')
def login(x:AuthIn):
    with conn() as c: u=c.execute('SELECT * FROM users WHERE email=?',(x.email.lower(),)).fetchone()
    if not u or not verify_password(x.password,u['password_hash']): raise HTTPException(401,'Incorrect email or password')
    return {'access_token':make_token(u['id']),'token_type':'bearer'}
@app.get('/restaurants')
def restaurants(city:str|None=None):
    with conn() as c:
        q='SELECT * FROM restaurants'; args=[]
        if city:q+=' WHERE lower(city)=lower(?)';args.append(city)
        return [dict(x) for x in c.execute(q,args).fetchall()]
@app.get('/menu/search')
def search_menu(q:str='',city:str|None=None,vegetarian:bool=False,no_allergens:str='',max_price:float|None=None,max_eta:int|None=None,min_spice:int=0):
    blocked={canonical_allergen(x) for x in no_allergens.split(',') if x.strip()}
    with conn() as c:
        rows=c.execute('''SELECT i.*,r.name restaurant,r.city,r.is_open,r.avg_eta,r.rating FROM items i JOIN restaurants r ON r.id=i.restaurant_id WHERE i.available=1 AND lower(i.name||' '||i.description||' '||i.tags) LIKE ? AND (? IS NULL OR lower(r.city)=lower(?)) AND (?=0 OR i.is_veg=1) AND (? IS NULL OR i.price<=?) AND (? IS NULL OR r.avg_eta<=?) AND i.spice_level>=?''',('%'+q.lower()+'%',city,city,int(vegetarian),max_price,max_price,max_eta,max_eta,min_spice)).fetchall()
    out=[]
    for x in rows:
        d=dict(x); allergens={canonical_allergen(a) for a in json.loads(d['allergens'] or '[]')}
        if blocked and (not d.get('allergen_info_known',0) or blocked & allergens): continue
        if not d['is_open']: continue
        out.append({**d,'allergens':sorted(allergens),'allergen_info_known':bool(d.get('allergen_info_known',0)),'tags':json.loads(d['tags'] or '[]')})
    return out
@app.get('/cart')
def get_cart(uid:int=Depends(current_user)):
    with conn() as c:return cart_data(c,uid)
@app.post('/cart/items')
def add_cart(x:AddIn,uid:int=Depends(current_user)):
    if x.quantity<1 or x.quantity>20: raise HTTPException(400,'Quantity must be between 1 and 20')
    with conn() as c:
        item=c.execute('SELECT i.*,r.is_open FROM items i JOIN restaurants r ON r.id=i.restaurant_id WHERE i.id=? AND i.available=1',(x.item_id,)).fetchone()
        if not item: raise HTTPException(404,'Menu item unavailable')
        if not item['is_open']: raise HTTPException(409,'Restaurant is closed')
        cid=cart_for(c,uid); c.execute('INSERT INTO cart_items(cart_id,item_id,quantity) VALUES(?,?,?) ON CONFLICT(cart_id,item_id) DO UPDATE SET quantity=quantity+excluded.quantity',(cid,x.item_id,x.quantity));c.commit();return cart_data(c,uid)
@app.delete('/cart/items/{item_id}')
def remove_cart(item_id:int,uid:int=Depends(current_user)):
    with conn() as c:
        c.execute('DELETE FROM cart_items WHERE item_id=? AND cart_id=(SELECT id FROM carts WHERE user_id=?)',(item_id,uid));c.commit();return cart_data(c,uid)
@app.delete('/cart')
def clear_cart(uid:int=Depends(current_user)):
    with conn() as c:c.execute('DELETE FROM cart_items WHERE cart_id=(SELECT id FROM carts WHERE user_id=?)',(uid,));c.commit();return cart_data(c,uid)
@app.post('/orders/prepare')
def prepare_order(uid:int=Depends(current_user)):
    with conn() as c:
        items=cart_data(c,uid)['items']
        if not items:raise HTTPException(400,'Your cart is empty')
        restaurants={x['restaurant'] for x in items}
        if len(restaurants)>1:raise HTTPException(400,'A cart can contain items from one restaurant only')
        rid=c.execute('SELECT r.id,r.avg_eta,r.is_open FROM restaurants r JOIN items i ON i.restaurant_id=r.id JOIN cart_items ci ON ci.item_id=i.id JOIN carts ca ON ca.id=ci.cart_id WHERE ca.user_id=? LIMIT 1',(uid,)).fetchone()
        if not rid or not rid['is_open']:raise HTTPException(409,'Restaurant is closed; ordering is blocked')
        total=round(sum(x['price']*x['quantity'] for x in items),2); code=secrets.token_urlsafe(8)
        c.execute('DELETE FROM pending_confirmations WHERE user_id=?',(uid,));c.execute('INSERT INTO pending_confirmations VALUES(?,?,?,?,?,?,?)',(code,uid,json.dumps(items),total,rid['id'],rid['avg_eta'],int(time.time())+300));c.commit()
        return {'confirmation_code':code,'expires_in_seconds':300,'total':total,'eta_minutes':rid['avg_eta'],'items':items,'message':'Review this order. No order has been placed yet.'}
@app.post('/orders/confirm/{code}')
def confirm_order(code:str,uid:int=Depends(current_user)):
    with conn() as c:
        p=c.execute('SELECT * FROM pending_confirmations WHERE code=? AND user_id=?',(code,uid)).fetchone()
        if not p:raise HTTPException(404,'Confirmation not found for this user')
        if p['expires_at']<int(time.time()):c.execute('DELETE FROM pending_confirmations WHERE code=?',(code,));c.commit();raise HTTPException(410,'Confirmation expired; prepare the order again')
        cur=c.execute('INSERT INTO orders(user_id,status,total,eta_minutes,restaurant_id) VALUES(?,?,?,?,?)',(uid,'PLACED',p['total'],p['eta_minutes'],p['restaurant_id']))
        oid=cur.lastrowid
        for x in json.loads(p['cart_snapshot']):c.execute('INSERT INTO order_items(order_id,item_id,item_name,unit_price,quantity) VALUES(?,?,?,?,?)',(oid,x['item_id'],x['name'],x['price'],x['quantity']))
        c.execute('DELETE FROM pending_confirmations WHERE code=?',(code,));c.execute('DELETE FROM cart_items WHERE cart_id=(SELECT id FROM carts WHERE user_id=?)',(uid,));c.commit()
        return {'order_id':oid,'status':'PLACED','total':p['total'],'eta_minutes':p['eta_minutes']}
@app.get('/orders')
def orders(uid:int=Depends(current_user)):
    with conn() as c:return [dict(x) for x in c.execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC',(uid,)).fetchall()]
@app.get('/orders/{order_id}')
def order_status(order_id:int,uid:int=Depends(current_user)):
    with conn() as c:
        o=c.execute('SELECT * FROM orders WHERE id=? AND user_id=?',(order_id,uid)).fetchone()
        if not o:raise HTTPException(404,'Order not found')
        # deterministic demo simulator; real deployments should use a background worker
        age=int(time.time())-int(time.mktime(time.strptime(o['created_at'],'%Y-%m-%d %H:%M:%S')))
        status='DELIVERED' if age>900 else 'OUT_FOR_DELIVERY' if age>300 else 'PREPARING' if age>60 else o['status']
        return {**dict(o),'simulated_status':status,'items':[dict(x) for x in c.execute('SELECT item_name,unit_price,quantity FROM order_items WHERE order_id=?',(order_id,)).fetchall()]}

@app.post('/chat/stream')
def chat_stream(x:ChatIn,uid:int=Depends(current_user)):
    """Small deterministic assistant fallback; real MCP clients use the MCP tools directly."""
    msg=x.message.lower()
    def gen():
        if any(w in msg for w in ['cart','basket']):
            with conn() as c: result=cart_data(c,uid)
            answer=f"Your cart total is ₹{result['total']:.0f} with {len(result['items'])} item(s)."
        elif 'order' in msg and any(w in msg for w in ['place','confirm','checkout']):
            answer='I can prepare your order for review, but I will never place it without your explicit confirmation. Use the Prepare order button below.'
        else:
            vegetarian=any(w in msg for w in ['vegetarian','veg']) and 'non-veg' not in msg
            maxp=re.search(r'(?:under|below|less than)\s*₹?\s*(\d+)',msg); eta=re.search(r'(?:within|in)\s*(\d+)\s*min',msg)
            spicy=any(w in msg for w in ['spicy','hot'])
            noall=re.search(r'no\s+([a-z, ]+?)(?:\s+(?:and|under|below|within)|$)',msg)
            blocked=noall.group(1).replace(' and ',',') if noall else ''
            with conn() as c:
                rows=c.execute('SELECT i.*,r.name restaurant,r.avg_eta,r.is_open FROM items i JOIN restaurants r ON r.id=i.restaurant_id WHERE i.available=1 AND r.is_open=1 AND (?=0 OR i.is_veg=1) AND (? IS NULL OR i.price<=?) AND (? IS NULL OR r.avg_eta<=?) AND i.spice_level>=?',(int(vegetarian),float(maxp.group(1)) if maxp else None,float(maxp.group(1)) if maxp else None,int(eta.group(1)) if eta else None,int(eta.group(1)) if eta else None,2 if spicy else 0)).fetchall()
            found=[]
            for z in rows:
                alls={a.lower() for a in json.loads(z['allergens'] or '[]')}
                if blocked and (not z['allergen_info_known'] or any(canonical_allergen(a) in alls for a in re.findall(r'[a-z]+',blocked))):continue
                found.append(dict(z))
            found=found[:5]
            answer='Here are matching menu options: '+', '.join(f"{z['name']} (₹{z['price']:.0f}, {z['avg_eta']} min)" for z in found) if found else 'I could not find a menu item matching every stated constraint. Try relaxing one requirement.'
        for chunk in answer.split(' '): yield 'data: '+json.dumps({'token':chunk+' '})+'\n\n'
        yield 'data: '+json.dumps({'done':True})+'\n\n'
    return StreamingResponse(gen(),media_type='text/event-stream')
