-- AgriConnect AI — Production PostgreSQL / Supabase Schema
CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  phone TEXT UNIQUE NOT NULL,
  role TEXT NOT NULL DEFAULT 'Farmer',
  location TEXT DEFAULT '',
  language TEXT DEFAULT 'English',
  crops_info TEXT DEFAULT '',
  wallet_balance NUMERIC(12,2) DEFAULT 0,
  reward_points INTEGER DEFAULT 0,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crops (
  id BIGSERIAL PRIMARY KEY,
  farmer_id BIGINT REFERENCES users(id),
  farmer_name TEXT NOT NULL,
  crop TEXT NOT NULL,
  qty INTEGER NOT NULL,
  quality TEXT NOT NULL,
  ai_quality_score INTEGER DEFAULT 92,
  price NUMERIC(12,2) NOT NULL,
  harvest_date TEXT DEFAULT '',
  location TEXT NOT NULL,
  details TEXT DEFAULT '',
  image_data TEXT DEFAULT '',
  emoji TEXT DEFAULT '🌱',
  status TEXT DEFAULT 'Open',
  auction_end TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bids (
  id BIGSERIAL PRIMARY KEY,
  crop_id BIGINT REFERENCES crops(id) ON DELETE CASCADE,
  crop_name TEXT NOT NULL,
  buyer_id BIGINT REFERENCES users(id),
  buyer_name TEXT NOT NULL,
  qty INTEGER NOT NULL,
  amount NUMERIC(12,2) NOT NULL,
  delivery TEXT DEFAULT 'Farm pickup',
  status TEXT DEFAULT 'Pending',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS transactions (
  id BIGSERIAL PRIMARY KEY,
  ref TEXT UNIQUE NOT NULL,
  crop_id BIGINT REFERENCES crops(id),
  crop_name TEXT NOT NULL,
  farmer_name TEXT NOT NULL,
  buyer_name TEXT NOT NULL,
  qty INTEGER NOT NULL,
  price NUMERIC(12,2) NOT NULL,
  total_amount NUMERIC(12,2) NOT NULL,
  status TEXT DEFAULT 'Completed',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS invoices (
  id BIGSERIAL PRIMARY KEY,
  invoice_number TEXT UNIQUE NOT NULL,
  transaction_id BIGINT UNIQUE REFERENCES transactions(id),
  transaction_ref TEXT NOT NULL,
  crop_id BIGINT REFERENCES crops(id),
  farmer_id BIGINT REFERENCES users(id),
  farmer_name TEXT NOT NULL,
  buyer_id BIGINT REFERENCES users(id),
  buyer_name TEXT NOT NULL,
  crop_name TEXT NOT NULL,
  qty_kg INTEGER NOT NULL,
  unit_price_qtl NUMERIC(12,2) NOT NULL,
  gross_amount NUMERIC(12,2) NOT NULL,
  transport_charges NUMERIC(12,2) DEFAULT 0,
  tax_rate NUMERIC(5,2) DEFAULT 0,
  tax_amount NUMERIC(12,2) DEFAULT 0,
  total_payable NUMERIC(12,2) NOT NULL,
  payment_status TEXT DEFAULT 'Pending',
  created_at TIMESTAMPTZ DEFAULT NOW()
);
