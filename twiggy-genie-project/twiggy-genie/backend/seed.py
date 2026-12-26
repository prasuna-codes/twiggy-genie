import json, os
from pathlib import Path
from db import conn

SAMPLE = [
 {'name':'Masala Junction','city':'Bengaluru','is_open':1,'avg_eta':25,'rating':4.4,'items':[
  {'name':'Paneer Tikka Roll','description':'Spicy grilled paneer wrap','price':189,'is_veg':1,'spice_level':3,'allergens':['dairy','gluten'],'tags':['spicy','popular']},
  {'name':'Veg Schezwan Rice','description':'Hot Indo-Chinese rice','price':210,'is_veg':1,'spice_level':3,'allergens':['soy'],'tags':['spicy']},
  {'name':'Chicken 65 Bowl','description':'Crispy spicy chicken','price':249,'is_veg':0,'spice_level':3,'allergens':['gluten'],'tags':['spicy']}]},
 {'name':'Green Leaf Kitchen','city':'Bengaluru','is_open':1,'avg_eta':28,'rating':4.6,'items':[
  {'name':'Andhra Veg Meals','description':'Traditional spicy vegetarian meal','price':199,'is_veg':1,'spice_level':3,'allergens':['dairy'],'tags':['spicy','thali']},
  {'name':'Mushroom Pepper Fry','description':'Peppery mushroom starter','price':175,'is_veg':1,'spice_level':2,'allergens':[],'tags':['spicy']}]},
 {'name':'Dosa Darbar','city':'Hyderabad','is_open':1,'avg_eta':35,'rating':4.2,'items':[
  {'name':'Ghee Masala Dosa','description':'Crispy dosa with potato masala','price':145,'is_veg':1,'spice_level':2,'allergens':['dairy'],'tags':['south indian']}]}
]

def normalize_dataset():
    """Accept dataset/restaurants.json in normalized form; otherwise seed a safe demo catalogue.
    Expected: [{name,city,is_open,avg_eta,rating,items:[{name,price,is_veg,spice_level,allergens,tags,description}]}]."""
    path=Path(os.getenv('DATASET_FILE', Path(__file__).resolve().parent.parent/'data'/'restaurants.json'))
    if path.exists():
        raw=json.loads(path.read_text(encoding='utf-8'))
        if isinstance(raw,dict): raw=raw.get('restaurants',raw.get('data',[]))
        if isinstance(raw,list) and raw and all(isinstance(x,dict) and 'items' in x for x in raw): return raw
    return SAMPLE

def seed():
    with conn() as c:
        if c.execute('SELECT COUNT(*) n FROM restaurants').fetchone()['n']: return
        for r in normalize_dataset():
            cur=c.execute('INSERT INTO restaurants(name,city,is_open,avg_eta,rating) VALUES(?,?,?,?,?)',(r.get('name','Restaurant'),r.get('city','Bengaluru'),int(r.get('is_open',1)),int(r.get('avg_eta',30)),float(r.get('rating',4))))
            for x in r.get('items',[]):
                c.execute('INSERT INTO items(restaurant_id,name,description,price,is_veg,spice_level,allergens,allergen_info_known,tags,available) VALUES(?,?,?,?,?,?,?,?,?,?)',(cur.lastrowid,x.get('name','Menu item'),x.get('description',''),float(x.get('price',0)),int(bool(x.get('is_veg',False))),int(x.get('spice_level',0)),json.dumps([str(a).lower() for a in x.get('allergens',[])]),int('allergens' in x and x.get('allergens') is not None),json.dumps([str(a).lower() for a in x.get('tags',[])]),int(x.get('available',True))))
        c.commit()
