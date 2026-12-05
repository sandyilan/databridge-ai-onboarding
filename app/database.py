import os
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    JSON,
    String,
    create_engine,
    func,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    sessionmaker,
)


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://routeready:routeready-local@localhost:5433/routeready",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    column_mapping: Mapped[dict] = mapped_column(JSON)
    rows_received: Mapped[int]
    rows_accepted: Mapped[int]
    rows_rejected: Mapped[int]
    rejected_rows: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("datasets.id"),
        index=True,
    )
    shipment_id: Mapped[str] = mapped_column(String(100))
    origin: Mapped[str] = mapped_column(String(255))
    destination: Mapped[str] = mapped_column(String(255))
    ship_date: Mapped[str] = mapped_column(String(10))
    delivered_at: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(100))


def create_tables():
    Base.metadata.create_all(engine)


def save_dataset(filename, column_mapping, accepted_rows, rejected_rows):
    with SessionLocal.begin() as session:
        dataset = Dataset(
            filename=filename,
            column_mapping=column_mapping,
            rows_received=len(accepted_rows) + len(rejected_rows),
            rows_accepted=len(accepted_rows),
            rows_rejected=len(rejected_rows),
            rejected_rows=rejected_rows,
        )

        session.add(dataset)
        session.flush()

        shipments = [
            Shipment(dataset_id=dataset.id, **row)
            for row in accepted_rows
        ]
        session.add_all(shipments)

        dataset_id = dataset.id

    return dataset_id