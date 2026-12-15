import base64, hashlib, hmac, json, os, time
from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException

load_dotenv()
SECRET = os.getenv("SECRET_KEY", "dev-secret").encode()

def hash_pw(pw: str, salt: str = "") -> str:
    salt = salt or os.urandom(8).hex()
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()

def check_pw(pw: str, stored: str) -> bool:
    return hmac.compare_digest(hash_pw(pw, stored.split("$")[0]), stored)

def _sign(body: str) -> str:
    return hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()

def make_token(username: str, role: str) -> str:
    data = {"u": username, "r": role, "e": int(time.time()) + 8 * 3600}
    body = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return body + "." + _sign(body)

def current_user(authorization: str = Header(default="")) -> dict:
    try:
        body, sig = authorization.removeprefix("Bearer ").split(".")
        if not hmac.compare_digest(sig, _sign(body)):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(body))
        if data["e"] < time.time():
            raise ValueError
        return {"username": data["u"], "role": data["r"]}
    except Exception:
        raise HTTPException(401, "Please log in")

def require(*roles):
    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Your role is not allowed to do this")
        return user
    return check
