"""Reproducible API smoke-evals. Run: python evaluate.py (API must be running)."""
import os, requests
BASE=os.getenv('API_URL','http://localhost:8000')
email='eval-twiggy@example.com'; password='EvalPassword123'
r=requests.post(BASE+'/auth/register',json={'email':email,'password':password})
if r.status_code==409:r=requests.post(BASE+'/auth/login',json={'email':email,'password':password})
r.raise_for_status();h={'Authorization':'Bearer '+r.json()['access_token']}
cases=[
 ('vegetarian_only',{'vegetarian':True},lambda x: all(i['is_veg']==1 for i in x)),
 ('budget_200',{'max_price':200},lambda x: all(i['price']<=200 for i in x)),
 ('eta_30',{'max_eta':30},lambda x: all(i['avg_eta']<=30 for i in x)),
 ('no_peanuts',{'no_allergens':'peanut'},lambda x: all('peanut' not in i['allergens'] for i in x)),
]
passed=0
for name,params,check in cases:
 res=requests.get(BASE+'/menu/search',params=params).json();ok=check(res);passed+=ok;print(('PASS' if ok else 'FAIL'),name,'returned',len(res),'items')
print(f'Accuracy: {passed}/{len(cases)} = {passed/len(cases)*100:.1f}% (demo smoke-eval; not the official hidden-test score)')
