import os, time
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import HTTPException, Header
pwd = CryptContext(schemes=['bcrypt'], deprecated='auto')
SECRET = os.getenv('JWT_SECRET', 'CHANGE_THIS_SECRET_BEFORE_DEPLOYMENT')
ALGO = 'HS256'

def hash_password(p): return pwd.hash(p)
def verify_password(p,h): return pwd.verify(p,h)
def make_token(user_id): return jwt.encode({'sub':str(user_id),'exp':int(time.time())+60*60*24*7}, SECRET, algorithm=ALGO)
def user_from_token(token):
    try: return int(jwt.decode(token, SECRET, algorithms=[ALGO])['sub'])
    except (JWTError, ValueError, KeyError): raise HTTPException(401, 'Invalid or expired access token')

def current_user(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer '): raise HTTPException(401, 'Bearer token required')
    return user_from_token(authorization[7:])
