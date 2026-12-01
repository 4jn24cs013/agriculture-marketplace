import os
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
import requests

AGMARKNET_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
DATA_GOV_API_KEY = os.getenv(
    "DATA_GOV_API_KEY",
    "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b",
)
CACHE_TTL_SECONDS = 900  # 15 minutes

TARGET_MANDIS = {
    "shivamogga": 18,
    "shimoga": 18,
    "bengaluru": 275,
    "bangalore": 275,
    "davanagere": 95,
    "mysuru": 210,
    "mysore": 210,
}

# In-memory cache: { crop: { "ts": float, "payload": dict } }
_MARKET_CACHE: Dict[str, Dict[str, Any]] = {}

DEMO_MANDI_DATA: Dict[str, List[Dict[str, Any]]] = {
    "Tomato": [
        {"mandi": "Shivamogga APMC", "district": "Shivamogga", "min_price": 2200, "max_price": 2900, "modal_price": 2650, "arrival_date": "Demo", "distance_km": 18},
        {"mandi": "Bengaluru (Yeshwanthpur)", "district": "Bengaluru", "min_price": 2400, "max_price": 3100, "modal_price": 2780, "arrival_date": "Demo", "distance_km": 275},
        {"mandi": "Davanagere Mandi", "district": "Davanagere", "min_price": 2100, "max_price": 2750, "modal_price": 2520, "arrival_date": "Demo", "distance_km": 95},
        {"mandi": "Mysuru APMC", "district": "Mysuru", "min_price": 2050, "max_price": 2700, "modal_price": 2475, "arrival_date": "Demo", "distance_km": 210},
    ],
    "Onion": [
        {"mandi": "Davanagere Mandi", "district": "Davanagere", "min_price": 1900, "max_price": 2500, "modal_price": 2250, "arrival_date": "Demo", "distance_km": 20},
        {"mandi": "Bengaluru (Yeshwanthpur)", "district": "Bengaluru", "min_price": 2100, "max_price": 2650, "modal_price": 2410, "arrival_date": "Demo", "distance_km": 260},
        {"mandi": "Shivamogga APMC", "district": "Shivamogga", "min_price": 1850, "max_price": 2400, "modal_price": 2180, "arrival_date": "Demo", "distance_km": 95},
        {"mandi": "Mysuru APMC", "district": "Mysuru", "min_price": 1950, "max_price": 2450, "modal_price": 2210, "arrival_date": "Demo", "distance_km": 210},
    ],
    "Rice": [
        {"mandi": "Mandya APMC", "district": "Mandya", "min_price": 3000, "max_price": 3600, "modal_price": 3350, "arrival_date": "Demo", "distance_km": 15},
        {"mandi": "Mysuru APMC", "district": "Mysuru", "min_price": 3100, "max_price": 3700, "modal_price": 3420, "arrival_date": "Demo", "distance_km": 45},
        {"mandi": "Bengaluru APMC", "district": "Bengaluru", "min_price": 3200, "max_price": 3800, "modal_price": 3510, "arrival_date": "Demo", "distance_km": 100},
        {"mandi": "Shivamogga APMC", "district": "Shivamogga", "min_price": 2950, "max_price": 3500, "modal_price": 3290, "arrival_date": "Demo", "distance_km": 18},
    ],
    "Wheat": [
        {"mandi": "Dharwad APMC", "district": "Dharwad", "min_price": 2200, "max_price": 2700, "modal_price": 2480, "arrival_date": "Demo", "distance_km": 30},
        {"mandi": "Belagavi Mandi", "district": "Belagavi", "min_price": 2300, "max_price": 2780, "modal_price": 2540, "arrival_date": "Demo", "distance_km": 80},
        {"mandi": "Bengaluru APMC", "district": "Bengaluru", "min_price": 2350, "max_price": 2850, "modal_price": 2620, "arrival_date": "Demo", "distance_km": 275},
        {"mandi": "Davanagere Mandi", "district": "Davanagere", "min_price": 2180, "max_price": 2650, "modal_price": 2450, "arrival_date": "Demo", "distance_km": 95},
    ],
    "Cotton": [
        {"mandi": "Raichur APMC", "district": "Raichur", "min_price": 6400, "max_price": 7200, "modal_price": 6900, "arrival_date": "Demo", "distance_km": 25},
        {"mandi": "Haveri Mandi", "district": "Haveri", "min_price": 6300, "max_price": 7100, "modal_price": 6780, "arrival_date": "Demo", "distance_km": 110},
        {"mandi": "Ballari APMC", "district": "Ballari", "min_price": 6350, "max_price": 7150, "modal_price": 6850, "arrival_date": "Demo", "distance_km": 150},
        {"mandi": "Davanagere Mandi", "district": "Davanagere", "min_price": 6250, "max_price": 7000, "modal_price": 6720, "arrival_date": "Demo", "distance_km": 95},
    ],
}


def _fetch_live_agmarknet(crop: str) -> Dict[str, Any]:
    now_ts = time.time()
    cached = _MARKET_CACHE.get(crop)
    if cached and (now_ts - cached["ts"] < CACHE_TTL_SECONDS):
        return cached["payload"]

    try:
        resp = requests.get(
            AGMARKNET_URL,
            params={
                "api-key": DATA_GOV_API_KEY,
                "format": "json",
                "limit": 50,
                "filters[commodity]": crop,
                "filters[state]": "Karnataka",
            },
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        records = data.get("records", [])
        if not records:
            raise ValueError("No records returned from data.gov.in")

        parsed: List[Dict[str, Any]] = []
        for rec in records:
            market = str(rec.get("market", "")).strip()
            district = str(rec.get("district", "")).strip()
            key_lower = (market + " " + district).lower()
            dist_km = 120
            for k, d in TARGET_MANDIS.items():
                if k in key_lower:
                    dist_km = d
                    break

            try:
                min_p = float(rec.get("min_price", 0))
                max_p = float(rec.get("max_price", 0))
                modal_p = float(rec.get("modal_price", 0))
            except (TypeError, ValueError):
                continue

            if modal_p <= 0:
                continue

            parsed.append(
                {
                    "mandi": market or district,
                    "district": district,
                    "min_price": min_p,
                    "max_price": max_p,
                    "modal_price": modal_p,
                    "arrival_date": rec.get("arrival_date", "Unknown"),
                    "distance_km": dist_km,
                }
            )

        if not parsed:
            raise ValueError("No valid price records parsed")

        # Prioritize target mandis (Shivamogga, Bengaluru, Davanagere, Mysuru)
        target_rows = [r for r in parsed if any(k in (r["mandi"] + " " + r["district"]).lower() for k in TARGET_MANDIS)]
        final_rows = target_rows[:6] if target_rows else parsed[:6]

        payload = {
            "is_live": True,
            "data_source": "Official Agmarknet (data.gov.in)",
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S IST"),
            "reporting_date": final_rows[0]["arrival_date"],
            "warning": None,
            "rows": final_rows,
        }
        _MARKET_CACHE[crop] = {"ts": now_ts, "payload": payload}
        return payload

    except Exception as exc:
        return {
            "is_live": False,
            "data_source": "DEMO DATA (Agmarknet API Unavailable)",
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S IST"),
            "reporting_date": "Illustrative Demo",
            "warning": f"Live Agmarknet API (data.gov.in) unavailable ({type(exc).__name__}). Displaying DEMO DATA — do not treat as live market quotes.",
            "rows": DEMO_MANDI_DATA.get(crop, DEMO_MANDI_DATA["Tomato"]),
        }


def get_market_intelligence(crop: str = "Tomato", qty_kg: int = 800, transport_rate_per_km: float = 18.0) -> Dict[str, Any]:
    live_res = _fetch_live_agmarknet(crop)
    rows = live_res["rows"]
    quintals = qty_kg / 100.0

    enriched = []
    for r in rows:
        modal_qtl = r["modal_price"]
        gross = modal_qtl * quintals
        transport_cost = round(r["distance_km"] * transport_rate_per_km, 2)
        net = round(gross - transport_cost, 2)
        enriched.append(
            {
                **r,
                "price": modal_qtl,
                "modal_per_kg": round(modal_qtl / 100.0, 2),
                "min_per_kg": round(r["min_price"] / 100.0, 2),
                "max_per_kg": round(r["max_price"] / 100.0, 2),
                "gross_revenue": round(gross, 2),
                "transport_cost": transport_cost,
                "net_profit": net,
            }
        )

    best = max(enriched, key=lambda x: x["net_profit"])
    history_7d = [round(best["modal_price"] * f, 0) for f in [0.92, 0.94, 0.93, 0.95, 0.97, 0.98, 1.0]]
    forecast_7d = [round(best["modal_price"] * f, 0) for f in [1.01, 1.02, 1.03, 1.04, 1.03, 1.05, 1.04]]

    return {
        "crop": crop,
        "is_live": live_res["is_live"],
        "data_source": live_res["data_source"],
        "reporting_date": live_res["reporting_date"],
        "last_updated": live_res["last_updated"],
        "warning": live_res["warning"],
        "mandis": enriched,
        "recommended_mandi": best["mandi"],
        "recommended_net_profit": best["net_profit"],
        "history_7d": history_7d,
        "forecast_7d": forecast_7d,
        "forecast_confidence": "84% (Illustrative AI Model)",
        "forecast_label": "AI-Generated 7-Day Forecast (Illustrative, not official Agmarknet data)",
        "advice": (
            f"Best net return for {qty_kg} kg {crop} is {best['mandi']} at ₹{best['modal_price']:,.0f}/qtl "
            f"(₹{best['modal_per_kg']}/kg) — estimated net ₹{best['net_profit']:,.0f} after ₹{best['transport_cost']:,.0f} transport."
        ),
    }


def answer_krishi_ai(question: str, language: str = "en-IN", context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    q = question.lower()
    ctx = context or {}
    open_listings = ctx.get("open_listings", 3)
    pending_bids = ctx.get("pending_bids", 4)
    best_bid = ctx.get("best_bid", 2520)

    if any(w in q for w in ["tomato", "onion", "rice", "wheat", "cotton", "price", "market", "mandi", "rate"]):
        crop = "Tomato"
        for c in ["Tomato", "Onion", "Rice", "Wheat", "Cotton"]:
            if c.lower() in q:
                crop = c
                break
        intel = get_market_intelligence(crop)
        source_tag = "Live Agmarknet" if intel["is_live"] else "DEMO DATA"
        reply = f"Krishi AI Market Insight ({crop} • {source_tag}): {intel['advice']}"
    elif any(w in q for w in ["bid", "offer", "best", "accept", "buyer"]):
        reply = (
            f"There are currently {pending_bids} pending buyer bids across {open_listings} open listings. "
            f"The highest active bid is ₹{best_bid:,.0f}/qtl. Compare delivery terms in Live Bidding before accepting."
        )
    elif any(w in q for w in ["list", "sell", "upload", "how"]):
        reply = (
            "To sell your harvest: 1) Open 'List Produce' (100% free for farmers), "
            "2) Upload a crop photo for AI quality grading, 3) Enter quantity, expected price & location, "
            "4) Publish to receive live competitive bids and earn +10 reward points."
        )
    elif any(w in q for w in ["reward", "point", "credit", "redeem", "equipment"]):
        reply = (
            "You earn loyalty reward points for profile completion (+20), listing crops (+10), "
            "and completing transactions (+50). Redeem points for seeds, fertilizers, and tools in the Equipment Marketplace. "
            "Points are loyalty credits, not cash or loans."
        )
    elif any(w in q for w in ["weather", "rain", "alert", "forecast"]):
        reply = (
            "Weather Advisory (Demo): Clear skies expected for the next 48 hours in central Karnataka. "
            "Ideal window for harvesting and sun-curing onions/tomatoes."
        )
    else:
        reply = (
            f"Namaste! I am Krishi AI. Right now you have {open_listings} open listings and {pending_bids} pending bids. "
            "Ask me about crop prices, best mandis, live bids, selling steps, weather alerts, or reward points."
        )

    return {"reply": reply, "language": language, "is_demo_ai": True}


def analyze_crop_quality(crop: str, filename: str, image_size: int) -> Dict[str, Any]:
    score = 91 + (len(filename) + image_size) % 7
    grade = "Premium" if score >= 95 else "Grade A" if score >= 90 else "Grade B"
    return {
        "crop": crop,
        "predicted_grade": grade,
        "quality_score": score,
        "freshness": "High (Harvest-fresh)",
        "defects_detected": "Minimal (< 3% surface blemish)",
        "confidence": "94% (Simulated Vision Model)",
        "note": "Demo AI quality assessment. Connect a trained CNN/Vision model for production grading.",
    }
