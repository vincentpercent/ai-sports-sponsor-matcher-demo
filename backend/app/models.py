from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class ManagerContact(BaseModel):
    full_name: Optional[str] = None
    position: Optional[str] = None
    email: Optional[str] = None

class Company(BaseModel):
    name: str
    domain: Optional[str] = None
    industry: Optional[str] = None
    region: Optional[str] = None
    description: Optional[str] = None
    size: Optional[str] = None
    founded: Optional[str] = None
    ownership: Optional[str] = None
    subsidiaries: List[Dict[str, str]] = Field(default_factory=list)
    social: Dict[str, str] = Field(default_factory=dict)
    manager: ManagerContact = Field(default_factory=ManagerContact)

class NewsItem(BaseModel):
    title: str
    url: str
    published_at: Optional[datetime] = None
    summary: Optional[str] = None

class Event(BaseModel):
    id: str
    title: str
    sport: str
    city: str
    region: str
    date: str
    audience: str
    media_assets: List[str]
    fit_score: Optional[float] = None

class CompanyProfile(BaseModel):
    company: Company
    website_facts: Dict[str, Any]
    products: List[str]
    brands: List[str]
    subsidiaries: List[Dict[str, str]]
    competitors: List[str]
    categories: List[str]
    news: List[NewsItem]
    opportunities: List[str]
    risks: List[str]
    recommended_events: List[Event]
    offer_email_subject: str
    offer_email_body: str
    business_brief: Dict[str, List[str]] = Field(default_factory=dict)

class RunParams(BaseModel):
    user_full_name: str
    user_position: str
