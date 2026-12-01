from pydantic import BaseModel, Field
from typing import Optional


class OTPRequest(BaseModel):
    phone: str = Field(..., min_length=6, max_length=15)
    role: str = "Farmer"


class OTPVerify(BaseModel):
    phone: str
    otp: str
    name: Optional[str] = None
    role: str = "Farmer"
    location: str = ""
    language: str = "English"
    crops_info: str = ""


class ProfileUpdate(BaseModel):
    user_id: Optional[int] = None
    name: str
    phone: str
    role: str = "Farmer"
    location: str = ""
    language: str = "English"
    crops_info: str = ""


class CropCreate(BaseModel):
    farmer_id: Optional[int] = 1
    farmer_name: str = "Farmer"
    crop: str
    qty: int = Field(..., gt=0)
    quality: str = "Grade A"
    ai_quality_score: int = 92
    price: float = Field(..., gt=0)
    harvest_date: str = ""
    location: str
    details: str = ""
    image_data: str = ""
    variety: str = "Local Hybrid"
    farming_method: str = "Traditional"


class CropUpdate(BaseModel):
    qty: Optional[int] = None
    quality: Optional[str] = None
    price: Optional[float] = None
    harvest_date: Optional[str] = None
    location: Optional[str] = None
    details: Optional[str] = None
    variety: Optional[str] = None
    farming_method: Optional[str] = None
    status: Optional[str] = None


class BidCreate(BaseModel):
    crop_id: int
    buyer_id: Optional[int] = 3
    buyer_name: str
    amount: float = Field(..., gt=0)
    delivery: str = "Farm pickup"


class WalletFund(BaseModel):
    user_id: Optional[int] = 3
    amount: float = Field(..., ge=100)


class RedeemRequest(BaseModel):
    user_id: Optional[int] = 1
    item_name: str
    category: str = "Equipment"
    points: int = Field(..., gt=0)
    price_paid: float = 0


class MessageCreate(BaseModel):
    crop_id: Optional[int] = None
    sender_name: str
    sender_role: str
    receiver_name: str
    text: str


class AIQuery(BaseModel):
    question: str
    language: str = "en-IN"
    crop: Optional[str] = None


class QualityCheckRequest(BaseModel):
    crop: str = "Tomato"
    filename: str = "sample.jpg"
    image_size: int = 0


class PaymentConfirmRequest(BaseModel):
    status: str = "Paid"  # Paid or Failed
    actor_name: str = "Admin"
    actor_role: str = "Admin"
    payment_ref: str = ""

