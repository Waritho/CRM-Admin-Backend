from sqlalchemy import Column, Integer, String, JSON
from app.database import Base

class PaymentProviderMaster(Base):
    __tablename__ = "payment_provider_master"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False)
    display_name = Column(String, nullable=False)
    required_fields = Column(JSON, nullable=False) # List of credential keys
