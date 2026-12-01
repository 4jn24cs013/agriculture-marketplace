# 🌱 AgriConnect AI — Intelligent Farmer-to-Market Direct Trading & Bidding Platform

AgriConnect AI is a full-stack agricultural technology platform built with **Python FastAPI**, **WebSockets**, **SQLite** (with a production **Supabase/PostgreSQL** schema included), and a responsive **Green / White / Dark** dashboard powered by **Chart.js** and **Web Speech API**.

## Key Features
- **Farmer Dashboard (100% Free)**: Mobile OTP login (`123456` demo OTP), digital profile, crop listing with AI image quality detection, bid management, profit & savings tracker, and loyalty rewards.
- **Buyer Dashboard**: Search & filter crops, direct farmer–buyer chat, competitive bidding, and a simulated prepaid wallet with transaction history.
- **Stock-Market-Style Live Bidding**: Real-time WebSocket updates (`/ws/bids`), multiple competing buyers, automatic listing closure on acceptance, and instant transaction recording.
- **Krishi AI & Multilingual Voice Assistant**: Supports all **22 scheduled Indian languages** with microphone input and voice responses, answering market, bidding, weather, and selling questions.
- **Market Intelligence**: Agmarknet/eNAM-style illustrative dataset with mandi comparison, 7-day price/demand forecast charts, and transport-adjusted net profit recommendations.
- **Rewards & Equipment Marketplace**: Non-cash loyalty points earned on registration, listings, and sales; redeemable for seeds, fertilizers, tools, and equipment.
- **Admin Dashboard**: Monitor users, listings, bids, transactions, and moderate listings.

## Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Run the FastAPI server**:
   ```bash
   python -m uvicorn backend.main:app --reload --port 8000
   ```
3. **Open in browser**:
   Visit `http://127.0.0.1:8000`

## Mandatory Demonstration Workflow
Click **▶ Run 800kg Tomato Demo** on the Overview hero banner (or perform step-by-step):
1. Farmer registers/logs in via OTP (`123456`).
2. Lists **800 kg Tomatoes** (+10 loyalty points).
3. Multiple buyers (**FreshMart Wholesale**, **GreenBasket Retail**) place competing bids.
4. Farmer accepts the highest bid → Listing closes automatically, transaction is recorded, and **+50 loyalty points** are awarded.
5. Buyer wallet funding can be tested in **Buyer Wallet** (simulated sandbox).
