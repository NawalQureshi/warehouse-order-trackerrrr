import os, requests
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only")
API = os.getenv("API_URL", "http://localhost:8000/api")
STATUSES = ["Packing", "Dispatched", "Delivered", "Exception"]
NEXT = {"Packing": ["Dispatched", "Exception"], "Dispatched": ["Delivered", "Exception"],
        "Exception": ["Packing"], "Delivered": []}

def api(method, path, **kw):
    """Call the backend with the user's token. Returns (ok, json)."""
    try:
        r = requests.request(method, API + path, timeout=60,
                             headers={"Authorization": "Bearer " + session.get("token", "")}, **kw)
        body = r.json()
        if r.status_code == 401 and session.get("token"):
            session.clear()
        return r.ok, body
    except (requests.RequestException, ValueError):
        return False, {"message": "Cannot reach the API. It may be starting up, so try again in a minute."}

def show_error(body):
    flash(" | ".join([body.get("message", "Request failed")] + body.get("errors", [])), "error")

def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "token" not in session:
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper

def form_data():
    data = {k: v.strip() for k, v in request.form.items()}
    try:
        data["quantity"] = int(data["quantity"])
    except (KeyError, ValueError):
        pass
    return data

@app.context_processor
def inject():
    return {"role": session.get("role"), "username": session.get("username"), "statuses": STATUSES}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ok, body = api("POST", "/login", json={"username": request.form.get("username", "").strip(),
                                                "password": request.form.get("password", "")})
        if ok:
            session.update(token=body["token"], username=body["username"], role=body["role"])
            return redirect(url_for("index"))
        show_error(body)
    return render_template("login.html")

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/")
@login_required
def index():
    q = {"status": request.args.get("status", ""), "search": request.args.get("search", ""),
         "page": max(request.args.get("page", 1, type=int), 1), "limit": 10}
    ok, body = api("GET", "/orders", params=q)
    if not ok:
        show_error(body)
        body = {"data": [], "total": 0}
    _, stats = api("GET", "/stats")
    return render_template("index.html", orders=body["data"], total=body["total"], q=q, stats=stats,
                           pages=max((body["total"] + 9) // 10, 1))

@app.route("/orders/new", methods=["GET", "POST"])
@login_required
def new():
    if request.method == "POST":
        ok, body = api("POST", "/orders", json=form_data())
        if ok:
            flash(f"Order {body['orderId']} created", "success")
            return redirect(url_for("detail", oid=body["orderId"]))
        show_error(body)
    return render_template("form.html", o=request.form, edit=False)

@app.get("/orders/<int:oid>")
@login_required
def detail(oid):
    ok, body = api("GET", f"/orders/{oid}")
    if not ok:
        show_error(body)
        return redirect(url_for("index"))
    return render_template("order.html", o=body, nxt=NEXT[body["status"]])

@app.route("/orders/<int:oid>/edit", methods=["GET", "POST"])
@login_required
def edit(oid):
    if request.method == "POST":
        ok, body = api("PUT", f"/orders/{oid}", json=form_data())
        if ok:
            flash("Order updated", "success")
            return redirect(url_for("detail", oid=oid))
        show_error(body)
        return render_template("form.html", o={**request.form, "orderId": oid}, edit=True)
    ok, body = api("GET", f"/orders/{oid}")
    if not ok:
        show_error(body)
        return redirect(url_for("index"))
    return render_template("form.html", o=body, edit=True)

@app.post("/orders/<int:oid>/status")
@login_required
def status(oid):
    ok, body = api("PATCH", f"/orders/{oid}/status", json={"status": request.form.get("status", ""),
                                                           "note": request.form.get("note", "").strip()})
    flash(f"Status changed to {body['status']}", "success") if ok else show_error(body)
    return redirect(url_for("detail", oid=oid))

@app.post("/orders/<int:oid>/delete")
@login_required
def delete(oid):
    ok, body = api("DELETE", f"/orders/{oid}")
    flash(body["message"], "success") if ok else show_error(body)
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(port=5000)
