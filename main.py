import csv
import io
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.database import get_conn, init_db
from backend.models import (
    AIQuery,
    BidCreate,
    CropCreate,
    CropUpdate,
    MessageCreate,
    OTPRequest,
    OTPVerify,
    PaymentConfirmRequest,
    ProfileUpdate,
    QualityCheckRequest,
    RedeemRequest,
    WalletFund,
)
from backend.ai_engine import analyze_crop_quality, answer_krishi_ai, get_market_intelligence

BASE_DIR = Path(__file__).resolve().parent.parent
EMOJI_MAP = {
    "Tomato": "🍅",
    "Onion": "🧅",
    "Rice": "🌾",
    "Wheat": "🌾",
    "Cotton": "☁️",
    "Sugarcane": "🎋",
    "Maize": "🌽",
    "Potato": "🥔",
}

app = FastAPI(title="AgriConnect AI API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    def __init__(self) -> None:
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for ws in self.active:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "AgriConnect AI"}


@app.websocket("/ws/bids")
async def websocket_bids(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)


@app.get("/api/state")
def get_state() -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    users = [dict(r) for r in cur.execute("SELECT * FROM users ORDER BY id ASC").fetchall()]
    crops = [dict(r) for r in cur.execute("SELECT * FROM crops ORDER BY id DESC").fetchall()]
    bids = [dict(r) for r in cur.execute("SELECT * FROM bids ORDER BY id DESC").fetchall()]
    transactions = [dict(r) for r in cur.execute("SELECT * FROM transactions ORDER BY id DESC").fetchall()]
    wallet_history = [dict(r) for r in cur.execute("SELECT * FROM wallet_history ORDER BY id DESC").fetchall()]
    points_history = [dict(r) for r in cur.execute("SELECT * FROM points_history ORDER BY id DESC").fetchall()]
    messages = [dict(r) for r in cur.execute("SELECT * FROM messages ORDER BY id ASC").fetchall()]
    equipment_orders = [dict(r) for r in cur.execute("SELECT * FROM equipment_orders ORDER BY id DESC").fetchall()]
    invoices = [dict(r) for r in cur.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()]
    audit_logs = [dict(r) for r in cur.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 50").fetchall()]
    conn.close()
    return {
        "users": users,
        "crops": crops,
        "bids": bids,
        "transactions": transactions,
        "wallet_history": wallet_history,
        "points_history": points_history,
        "messages": messages,
        "equipment_orders": equipment_orders,
        "invoices": invoices,
        "audit_logs": audit_logs,
        "public_base_url": os.getenv("PUBLIC_BASE_URL", "").rstrip("/"),
    }


@app.post("/api/auth/request-otp")
def request_otp(req: OTPRequest) -> Dict[str, Any]:
    return {
        "message": f"Demo OTP sent to {req.phone}",
        "demo_otp": "123456",
        "is_simulated": True,
    }


@app.post("/api/auth/verify-otp")
def verify_otp(req: OTPVerify) -> Dict[str, Any]:
    if req.otp != "123456":
        raise HTTPException(status_code=400, detail="Invalid OTP. Use demo OTP 123456.")
    conn = get_conn()
    cur = conn.cursor()
    existing = cur.execute("SELECT * FROM users WHERE phone = ?", (req.phone,)).fetchone()
    now = datetime.utcnow().isoformat()
    if existing:
        user = dict(existing)
    else:
        name = req.name or f"{req.role} {req.phone[-4:]}"
        pts = 20 if req.role == "Farmer" else 0
        bal = 5000 if req.role == "Buyer" else 0
        cur.execute(
            """
            INSERT INTO users (name, phone, role, location, language, crops_info, wallet_balance, reward_points, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, req.phone, req.role, req.location, req.language, req.crops_info, bal, pts, now),
        )
        uid = cur.lastrowid
        if pts > 0:
            cur.execute(
                "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
                (uid, "Free Farmer Registration Bonus", pts, now),
            )
        conn.commit()
        user = dict(cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    conn.close()
    return {"user": user, "message": "OTP verified successfully"}


@app.post("/api/profile")
def update_profile(req: ProfileUpdate) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    if req.user_id:
        cur.execute(
            """
            UPDATE users SET name=?, phone=?, role=?, location=?, language=?, crops_info=?
            WHERE id=?
            """,
            (req.name, req.phone, req.role, req.location, req.language, req.crops_info, req.user_id),
        )
        uid = req.user_id
    else:
        existing = cur.execute("SELECT id FROM users WHERE phone = ?", (req.phone,)).fetchone()
        if existing:
            uid = existing["id"]
            cur.execute(
                "UPDATE users SET name=?, role=?, location=?, language=?, crops_info=? WHERE id=?",
                (req.name, req.role, req.location, req.language, req.crops_info, uid),
            )
        else:
            cur.execute(
                """
                INSERT INTO users (name, phone, role, location, language, crops_info, wallet_balance, reward_points, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (req.name, req.phone, req.role, req.location, req.language, req.crops_info, 0, 20, now),
            )
            uid = cur.lastrowid
            cur.execute(
                "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
                (uid, "Profile Completion Bonus", 20, now),
            )
    conn.commit()
    user = dict(cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    conn.close()
    return {"user": user, "message": "Profile saved"}


@app.post("/api/crops")
async def create_crop(req: CropCreate) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow()
    auction_end = (now + timedelta(hours=12)).isoformat()
    emoji = EMOJI_MAP.get(req.crop, "🌱")
    qr_token = uuid.uuid4().hex[:12]
    batch_id = f"BATCH-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    cur.execute(
        """
        INSERT INTO crops (farmer_id, farmer_name, crop, qty, quality, ai_quality_score, price, harvest_date, location, details, image_data, emoji, status, auction_end, created_at, batch_id, variety, farming_method, qr_token)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?, ?, ?, ?, ?, ?)
        """,
        (
            req.farmer_id or 1,
            req.farmer_name,
            req.crop,
            req.qty,
            req.quality,
            req.ai_quality_score,
            req.price,
            req.harvest_date,
            req.location,
            req.details,
            req.image_data,
            emoji,
            auction_end,
            now.isoformat(),
            batch_id,
            req.variety,
            req.farming_method,
            qr_token,
        ),
    )
    crop_id = cur.lastrowid
    if req.farmer_id:
        cur.execute("UPDATE users SET reward_points = reward_points + 10 WHERE id = ?", (req.farmer_id,))
        cur.execute(
            "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
            (req.farmer_id, f"Listed {req.crop} ({req.qty} kg)", 10, now.isoformat()),
        )
    conn.commit()
    crop = dict(cur.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone())
    conn.close()
    await manager.broadcast({"event": "crop_created", "crop": crop})
    return {"crop": crop, "points_awarded": 10}


@app.put("/api/crops/{crop_id}")
async def update_crop(crop_id: int, req: CropUpdate) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    existing = cur.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Crop listing not found")

    fields = {k: v for k, v in req.model_dump().items() if v is not None}
    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        cur.execute(f"UPDATE crops SET {set_clause} WHERE id = ?", (*fields.values(), crop_id))
        conn.commit()

    updated = dict(cur.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone())
    conn.close()
    await manager.broadcast({"event": "crop_updated", "crop": updated})
    return {"crop": updated, "message": "Listing updated (QR code preserved)"}


@app.get("/api/public/crop/{qr_token}")
def get_public_crop(qr_token: str) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM crops WHERE qr_token = ?", (qr_token,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Crop QR not found")
    c = dict(row)
    # Never expose private farmer information (phone, wallet, etc.)
    return {
        "crop_id": c["id"],
        "batch_id": c.get("batch_id") or f"BATCH-{c['id']:04d}",
        "qr_token": c["qr_token"],
        "crop": c["crop"],
        "variety": c.get("variety") or "Local Hybrid",
        "farming_method": c.get("farming_method") or "Traditional",
        "farmer_name": c["farmer_name"],
        "location": c["location"],
        "qty_kg": c["qty"],
        "harvest_date": c.get("harvest_date") or "Fresh Harvest",
        "quality": c["quality"],
        "ai_quality_score": c.get("ai_quality_score", 92),
        "price_qtl": c["price"],
        "price_kg": round(float(c["price"]) / 100.0, 2),
        "status": c["status"],
        "details": c.get("details") or "",
        "image_data": c.get("image_data") or "",
        "emoji": c.get("emoji") or "🌱",
    }


@app.get("/crop/{qr_token}", response_class=HTMLResponse)
def public_crop_page(qr_token: str) -> HTMLResponse:
    data = get_public_crop(qr_token)
    img_html = (
        f'<img src="{data["image_data"]}" alt="{data["crop"]}" style="width:100%;max-height:240px;object-fit:cover;border-radius:14px;margin-bottom:14px" />'
        if data["image_data"]
        else f'<div style="font-size:64px;text-align:center;padding:18px;background:var(--surface-alt);border-radius:14px;margin-bottom:14px">{data["emoji"]}</div>'
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{data['crop']} ({data['batch_id']}) — AgriConnect AI</title>
  <link rel="stylesheet" href="/static/styles.css" />
</head>
<body>
  <header>
    <div class="brand">🌱 AgriConnect AI <span class="tag live">Verified Crop QR</span></div>
    <a href="/" style="text-decoration:none"><button class="alt">Open Platform</button></a>
  </header>
  <main style="max-width:720px;margin:20px auto;padding:16px">
    <div class="card">
      {img_html}
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
        <h1 style="margin:0">{data['crop']} — {data['variety']}</h1>
        <span class="tag {'live' if data['status']=='Open' else 'demo'}">{data['status']}</span>
      </div>
      <p class="muted">Crop ID: <b>#{data['crop_id']}</b> • Batch ID: <b>{data['batch_id']}</b></p>
      <div class="grid two" style="margin-top:14px">
        <div class="card" style="margin:0"><strong>Farmer</strong><p>{data['farmer_name']} ({data['location']})</p></div>
        <div class="card" style="margin:0"><strong>Available Quantity</strong><p>{data['qty_kg']} kg</p></div>
        <div class="card" style="margin:0"><strong>Price</strong><p>₹{data['price_qtl']:,.0f}/qtl (₹{data['price_kg']}/kg)</p></div>
        <div class="card" style="margin:0"><strong>Quality &amp; AI Score</strong><p>{data['quality']} (AI {data['ai_quality_score']}%)</p></div>
        <div class="card" style="margin:0"><strong>Harvest Date</strong><p>{data['harvest_date']}</p></div>
        <div class="card" style="margin:0"><strong>Farming Method</strong><p>{data['farming_method']}</p></div>
      </div>
      <div class="notice" style="margin-top:14px"><strong>Details:</strong> {data['details'] or 'Direct farm-to-market produce.'}</div>
      <div class="row" style="margin-top:14px">
        <a href="/" style="flex:1"><button style="width:100%">Place Bid on AgriConnect AI</button></a>
      </div>
    </div>
  </main>
</body>
</html>"""
    return HTMLResponse(content=html)


@app.delete("/api/crops/{crop_id}")
async def delete_crop(crop_id: int) -> Dict[str, str]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM crops WHERE id = ?", (crop_id,))
    conn.commit()
    conn.close()
    await manager.broadcast({"event": "crop_deleted", "crop_id": crop_id})
    return {"message": "Listing removed"}


@app.post("/api/bids")
async def place_bid(req: BidCreate) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    crop = cur.execute("SELECT * FROM crops WHERE id = ?", (req.crop_id,)).fetchone()
    if not crop:
        conn.close()
        raise HTTPException(status_code=404, detail="Crop listing not found")
    if crop["status"] != "Open":
        conn.close()
        raise HTTPException(status_code=400, detail="Listing is already closed")

    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO bids (crop_id, crop_name, buyer_id, buyer_name, qty, amount, delivery, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
        """,
        (req.crop_id, crop["crop"], req.buyer_id or 3, req.buyer_name, crop["qty"], req.amount, req.delivery, now),
    )
    bid_id = cur.lastrowid
    conn.commit()
    bid = dict(cur.execute("SELECT * FROM bids WHERE id = ?", (bid_id,)).fetchone())
    conn.close()
    await manager.broadcast({"event": "bid_placed", "bid": bid})
    return {"bid": bid}


@app.post("/api/bids/{bid_id}/accept")
async def accept_bid(bid_id: int) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    bid = cur.execute("SELECT * FROM bids WHERE id = ?", (bid_id,)).fetchone()
    if not bid:
        conn.close()
        raise HTTPException(status_code=404, detail="Bid not found")
    if bid["status"] != "Pending":
        conn.close()
        raise HTTPException(status_code=400, detail="Bid is already processed")

    crop = cur.execute("SELECT * FROM crops WHERE id = ?", (bid["crop_id"],)).fetchone()
    if not crop:
        conn.close()
        raise HTTPException(status_code=404, detail="Crop listing not found")

    now_dt = datetime.utcnow()
    now = now_dt.isoformat()

    cur.execute("UPDATE bids SET status = 'Accepted' WHERE id = ?", (bid_id,))
    cur.execute(
        "UPDATE bids SET status = 'Not selected' WHERE crop_id = ? AND id != ? AND status = 'Pending'",
        (bid["crop_id"], bid_id),
    )
    cur.execute("UPDATE crops SET status = 'Closed' WHERE id = ?", (bid["crop_id"],))

    gross_amount = round((bid["qty"] / 100.0) * bid["amount"], 2)
    transport_charges = 0.0 if "pickup" in str(bid["delivery"]).lower() else 350.0
    tax_rate = 0.0  # Agricultural produce exempt unless configured
    tax_amount = round(gross_amount * (tax_rate / 100.0), 2)
    total_payable = round(gross_amount + transport_charges + tax_amount, 2)

    ref = f"AGR-{int(now_dt.timestamp())}-{bid_id}"
    farmer_name = crop["farmer_name"]

    cur.execute(
        """
        INSERT INTO transactions (ref, crop_id, crop_name, farmer_name, buyer_name, qty, price, total_amount, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending Payment', ?)
        """,
        (ref, bid["crop_id"], bid["crop_name"], farmer_name, bid["buyer_name"], bid["qty"], bid["amount"], total_payable, now),
    )
    tx_id = cur.lastrowid

    # Prevent duplicate invoice for the same transaction
    existing_inv = cur.execute("SELECT * FROM invoices WHERE transaction_id = ?", (tx_id,)).fetchone()
    if not existing_inv:
        farmer_row = cur.execute("SELECT * FROM users WHERE id = ? OR name = ?", (crop["farmer_id"], farmer_name)).fetchone()
        buyer_row = cur.execute("SELECT * FROM users WHERE id = ? OR name = ?", (bid["buyer_id"], bid["buyer_name"])).fetchone()
        inv_num = f"INV-{now_dt.strftime('%Y%m%d')}-{tx_id:04d}"
        cur.execute(
            """
            INSERT INTO invoices (
                invoice_number, transaction_id, transaction_ref, crop_id,
                farmer_id, farmer_name, farmer_location, farmer_phone,
                buyer_id, buyer_name, buyer_location, buyer_phone,
                crop_name, qty_kg, unit_price_qtl, gross_amount,
                transport_charges, tax_rate, tax_amount, total_payable,
                payment_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
            """,
            (
                inv_num, tx_id, ref, bid["crop_id"],
                crop["farmer_id"], farmer_name,
                farmer_row["location"] if farmer_row else crop["location"],
                farmer_row["phone"] if farmer_row else "",
                bid["buyer_id"], bid["buyer_name"],
                buyer_row["location"] if buyer_row else bid["delivery"],
                buyer_row["phone"] if buyer_row else "",
                bid["crop_name"], bid["qty"], bid["amount"], gross_amount,
                transport_charges, tax_rate, tax_amount, total_payable,
                now,
            ),
        )
        cur.execute(
            "INSERT INTO audit_logs (actor_name, actor_role, action, entity_type, entity_id, details, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (farmer_name, "Farmer", "AUTO_GENERATE_INVOICE", "Invoice", inv_num, f"Generated for {ref}, status=Pending", now),
        )

    if crop["farmer_id"]:
        cur.execute("UPDATE users SET reward_points = reward_points + 50 WHERE id = ?", (crop["farmer_id"],))
        cur.execute(
            "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
            (crop["farmer_id"], f"Completed sale {ref} ({bid['crop_name']})", 50, now),
        )

    conn.commit()
    tx = dict(cur.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone())
    inv = dict(cur.execute("SELECT * FROM invoices WHERE transaction_id = ?", (tx_id,)).fetchone())
    conn.close()
    await manager.broadcast({"event": "bid_accepted", "transaction": tx, "invoice": inv, "crop_id": bid["crop_id"]})
    return {"transaction": tx, "invoice": inv, "points_awarded": 50}


@app.post("/api/bids/{bid_id}/reject")
async def reject_bid(bid_id: int) -> Dict[str, str]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE bids SET status = 'Rejected' WHERE id = ?", (bid_id,))
    conn.commit()
    conn.close()
    await manager.broadcast({"event": "bid_rejected", "bid_id": bid_id})
    return {"message": "Bid rejected"}


@app.post("/api/wallet/fund")
def fund_wallet(req: WalletFund) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    uid = req.user_id or 3
    cur.execute("UPDATE users SET wallet_balance = wallet_balance + ? WHERE id = ?", (req.amount, uid))
    cur.execute(
        "INSERT INTO wallet_history (user_id, type, amount, note, created_at) VALUES (?, ?, ?, ?, ?)",
        (uid, "Sandbox add funds", req.amount, "Simulated", now),
    )
    conn.commit()
    user = dict(cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    conn.close()
    return {"wallet_balance": user["wallet_balance"], "message": "Demo wallet funded (Simulated)"}


@app.post("/api/rewards/redeem")
def redeem_points(req: RedeemRequest) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    uid = req.user_id or 1
    user = cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if not user or user["reward_points"] < req.points:
        conn.close()
        raise HTTPException(status_code=400, detail="Insufficient reward points")
    now = datetime.utcnow().isoformat()
    cur.execute("UPDATE users SET reward_points = reward_points - ? WHERE id = ?", (req.points, uid))
    cur.execute(
        "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
        (uid, f"Redeemed: {req.item_name}", -req.points, now),
    )
    cur.execute(
        "INSERT INTO equipment_orders (user_id, item_name, category, points_used, price_paid, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (uid, req.item_name, req.category, req.points, req.price_paid, "Confirmed (Demo)", now),
    )
    conn.commit()
    updated = dict(cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    conn.close()
    return {"reward_points": updated["reward_points"], "message": f"Redeemed {req.item_name}"}


@app.post("/api/messages")
def send_message(req: MessageCreate) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO messages (crop_id, sender_name, sender_role, receiver_name, text, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (req.crop_id, req.sender_name, req.sender_role, req.receiver_name, req.text, now),
    )
    mid = cur.lastrowid
    conn.commit()
    msg = dict(cur.execute("SELECT * FROM messages WHERE id = ?", (mid,)).fetchone())
    conn.close()
    return {"message": msg}


@app.get("/api/market-intel")
def market_intel(crop: str = "Tomato", qty_kg: int = 800, transport_rate: float = 18.0) -> Dict[str, Any]:
    return get_market_intelligence(crop, qty_kg, transport_rate)


@app.post("/api/ai/ask")
def ai_ask(req: AIQuery) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    open_listings = cur.execute("SELECT COUNT(*) FROM crops WHERE status='Open'").fetchone()[0]
    pending_bids = cur.execute("SELECT COUNT(*) FROM bids WHERE status='Pending'").fetchone()[0]
    best_row = cur.execute("SELECT MAX(amount) FROM bids WHERE status='Pending'").fetchone()[0]
    conn.close()
    return answer_krishi_ai(
        req.question,
        req.language,
        {"open_listings": open_listings, "pending_bids": pending_bids, "best_bid": best_row or 0},
    )


@app.post("/api/ai/quality")
def ai_quality(req: QualityCheckRequest) -> Dict[str, Any]:
    return analyze_crop_quality(req.crop, req.filename, req.image_size)


@app.get("/api/invoices")
def list_invoices(role: str = "Admin", user_name: str = "", search: str = "") -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    rows = [dict(r) for r in cur.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()]
    conn.close()

    # Role-based access control: never expose one farmer's private invoice to another farmer
    if role == "Farmer" and user_name:
        rows = [r for r in rows if r["farmer_name"].lower() == user_name.lower()]
    elif role == "Buyer" and user_name:
        rows = [r for r in rows if r["buyer_name"].lower() == user_name.lower()]

    if search:
        q = search.lower()
        rows = [
            r for r in rows
            if q in r["invoice_number"].lower()
            or q in r["transaction_ref"].lower()
            or q in r["crop_name"].lower()
            or q in r["farmer_name"].lower()
            or q in r["buyer_name"].lower()
        ]
    return {"invoices": rows}


@app.post("/api/invoices/{invoice_id}/confirm-payment")
async def confirm_invoice_payment(invoice_id: int, req: PaymentConfirmRequest) -> Dict[str, Any]:
    if req.status not in ("Paid", "Failed"):
        raise HTTPException(status_code=400, detail="Status must be Paid or Failed")
    conn = get_conn()
    cur = conn.cursor()
    inv = cur.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not inv:
        conn.close()
        raise HTTPException(status_code=404, detail="Invoice not found")

    now = datetime.utcnow().isoformat()
    tx_status = "Completed" if req.status == "Paid" else "Payment Failed"
    cur.execute("UPDATE invoices SET payment_status = ? WHERE id = ?", (req.status, invoice_id))
    cur.execute("UPDATE transactions SET status = ? WHERE id = ?", (tx_status, inv["transaction_id"]))
    cur.execute(
        "INSERT INTO audit_logs (actor_name, actor_role, action, entity_type, entity_id, details, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (req.actor_name, req.actor_role, f"PAYMENT_{req.status.upper()}", "Invoice", inv["invoice_number"], f"Ref: {req.payment_ref or 'Verified'}", now),
    )
    conn.commit()
    updated = dict(cur.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone())
    conn.close()
    await manager.broadcast({"event": "payment_updated", "invoice": updated})
    return {"invoice": updated, "message": f"Payment marked as {req.status}"}


@app.get("/api/reports/summary")
def reports_summary(period: str = "monthly", start_date: str = "", end_date: str = "") -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    invoices = [dict(r) for r in cur.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()]
    conn.close()

    now = datetime.utcnow()
    if start_date and end_date:
        filtered = [i for i in invoices if start_date <= i["created_at"][:10] <= end_date]
    elif period == "daily":
        today = now.strftime("%Y-%m-%d")
        filtered = [i for i in invoices if i["created_at"][:10] == today]
    elif period == "weekly":
        week_ago = (now - timedelta(days=7)).isoformat()
        filtered = [i for i in invoices if i["created_at"] >= week_ago]
    else:
        month_prefix = now.strftime("%Y-%m")
        filtered = [i for i in invoices if i["created_at"][:7] == month_prefix]

    total_tx = len(filtered)
    total_qty = sum(i["qty_kg"] for i in filtered)
    gross_value = round(sum(i["gross_amount"] for i in filtered), 2)
    transport_total = round(sum(i["transport_charges"] for i in filtered), 2)
    total_sales = round(sum(i["total_payable"] for i in filtered), 2)
    paid_invoices = [i for i in filtered if i["payment_status"] == "Paid"]
    pending_invoices = [i for i in filtered if i["payment_status"] == "Pending"]
    failed_invoices = [i for i in filtered if i["payment_status"] == "Failed"]

    crop_wise: Dict[str, float] = {}
    farmer_wise: Dict[str, float] = {}
    buyer_wise: Dict[str, float] = {}
    for i in filtered:
        crop_wise[i["crop_name"]] = round(crop_wise.get(i["crop_name"], 0) + i["total_payable"], 2)
        farmer_wise[i["farmer_name"]] = round(farmer_wise.get(i["farmer_name"], 0) + i["total_payable"], 2)
        buyer_wise[i["buyer_name"]] = round(buyer_wise.get(i["buyer_name"], 0) + i["total_payable"], 2)

    return {
        "period": period,
        "total_transactions": total_tx,
        "total_invoices": total_tx,
        "total_qty_kg": total_qty,
        "gross_value": gross_value,
        "transport_charges": transport_total,
        "total_sales_value": total_sales,
        "paid_count": len(paid_invoices),
        "paid_amount": round(sum(i["total_payable"] for i in paid_invoices), 2),
        "pending_count": len(pending_invoices),
        "pending_amount": round(sum(i["total_payable"] for i in pending_invoices), 2),
        "failed_count": len(failed_invoices),
        "crop_wise": crop_wise,
        "farmer_wise": farmer_wise,
        "buyer_wise": buyer_wise,
        "records": filtered,
    }


@app.get("/api/reports/export/csv")
def export_reports_csv(period: str = "monthly", start_date: str = "", end_date: str = "") -> StreamingResponse:
    summary = reports_summary(period, start_date, end_date)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Invoice_Number", "Transaction_Ref", "Date", "Crop", "Qty_Kg", "Unit_Price_Qtl", "Gross_Amount", "Transport_Charges", "Tax_Amount", "Total_Payable", "Payment_Status", "Farmer", "Buyer"])
    for r in summary["records"]:
        writer.writerow([
            r["invoice_number"], r["transaction_ref"], r["created_at"][:10],
            r["crop_name"], r["qty_kg"], r["unit_price_qtl"], r["gross_amount"],
            r["transport_charges"], r["tax_amount"], r["total_payable"],
            r["payment_status"], r["farmer_name"], r["buyer_name"],
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=agriconnect_{period}_report.csv"},
    )


static_dir = BASE_DIR / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(BASE_DIR / "index.html"))
