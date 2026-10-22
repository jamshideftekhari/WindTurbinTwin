# app/models.py — SQLAlchemy ORM models (turbines.db schema)
# Matches the SQLite schema in windtwin-mvp-design.docx §3.1

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Farm(Base):
    __tablename__ = "farms"

    farm_id    = Column(String, primary_key=True)
    name       = Column(String, nullable=False)
    location   = Column(Text,   nullable=True)
    created_at = Column(DateTime, nullable=False)

    turbines = relationship("Turbine", back_populates="farm", lazy="selectin")


class Turbine(Base):
    __tablename__ = "turbines"

    turbine_id     = Column(String, primary_key=True)
    name           = Column(String, nullable=False)
    farm_id        = Column(String, ForeignKey("farms.farm_id"), nullable=True)
    model          = Column(String, nullable=False)
    rated_power_kw = Column(Float,  nullable=False)
    lat            = Column(Float,  nullable=True)
    lng            = Column(Float,  nullable=True)
    status         = Column(String, nullable=False, default="Unregistered")
    commissioned_at = Column(DateTime, nullable=False)
    updated_at      = Column(DateTime, nullable=False)

    farm    = relationship("Farm",    back_populates="turbines", lazy="selectin")
    pi_node = relationship("PiNode",  back_populates="turbine",  lazy="selectin",
                           uselist=False)


class PiNode(Base):
    __tablename__ = "pi_nodes"

    pi_id         = Column(String,  primary_key=True)
    turbine_id    = Column(String,  ForeignKey("turbines.turbine_id"), nullable=False)
    mac_address   = Column(String,  nullable=False, unique=True)
    mqtt_client_id = Column(String, nullable=False, unique=True)
    registered_at = Column(DateTime, nullable=False)
    active        = Column(Boolean,  nullable=False, default=True)

    turbine = relationship("Turbine", back_populates="pi_node", lazy="selectin")
