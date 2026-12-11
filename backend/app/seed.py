import math
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Area, CitizenReport, Drain, Node, WorkOrder

SIM_NODES = [
    ("SIM-SILK", "Silk Board", 12.9177, 77.6233),
    ("SIM-BELL", "Bellandur", 12.9304, 77.6784),
    ("SIM-HEBB", "Hebbal", 13.0358, 77.5970),
    ("SIM-MANY", "Manyata", 13.0489, 77.6206),
    ("SIM-KRPU", "KR Puram", 13.0074, 77.6960),
    ("SIM-KORA", "Koramangala", 12.9352, 77.6245),
    ("SIM-WHIT", "Whitefield", 12.9698, 77.7500),
    ("SIM-MARA", "Marathahalli", 12.9591, 77.6974),
    ("SIM-HSR", "HSR Layout", 12.9116, 77.6474),
    ("SIM-MAJE", "Majestic", 12.9767, 77.5713),
    ("SIM-YELA", "Yelahanka", 13.1007, 77.5963),
    ("SIM-ECIT", "Electronic City", 12.8452, 77.6602),
]

EXTRA_AREAS = [
    ("AREA-BTM", "BTM Layout", 12.9166, 77.6101),
    ("AREA-JAYA", "Jayanagar", 12.9308, 77.5838),
    ("AREA-INDI", "Indiranagar", 12.9784, 77.6408),
    ("AREA-MALL", "Malleshwaram", 13.0035, 77.5643),
    ("AREA-BANA", "Banashankari", 12.9255, 77.5468),
    ("AREA-RAJA", "Rajajinagar", 12.9916, 77.5525),
    ("AREA-DOML", "Domlur", 12.9610, 77.6387),
    ("AREA-BOMM", "Bommanahalli", 12.9081, 77.6238),
]


def seed_all(db: Session) -> None:
    now = datetime.now(timezone.utc)
    rng = random.Random(settings.SIM_SEED)

    # Real node
    if settings.REAL_NODE_ID:
        if not db.query(Node).filter(Node.id == settings.REAL_NODE_ID).first():
            db.add(
                Node(
                    id=settings.REAL_NODE_ID,
                    name=settings.REAL_NODE_NAME,
                    lat=settings.REAL_NODE_LAT,
                    lng=settings.REAL_NODE_LNG,
                    is_simulated=False,
                )
            )

    # 12 simulated nodes
    if db.query(Node).filter(Node.is_simulated.is_(True)).count() == 0:
        for nid, name, lat, lng in SIM_NODES[: settings.SIM_NODE_COUNT]:
            db.add(
                Node(
                    id=nid,
                    name=name,
                    lat=lat,
                    lng=lng,
                    is_simulated=True,
                    baseline_a=1.0,
                    baseline_b=0.15,
                    baseline_sigma=0.3,
                    baseline_source="learned",
                    baseline_n=120,
                    baseline_learned_at=now - timedelta(days=1),
                )
            )

    # Areas
    if db.query(Area).count() == 0:
        for nid, name, lat, lng in SIM_NODES:
            db.add(Area(id=f"AREA-{nid[4:]}", name=name, lat=lat, lng=lng))
        for aid, name, lat, lng in EXTRA_AREAS:
            db.add(Area(id=aid, name=name, lat=lat, lng=lng))

    # 40 simulated drains
    if db.query(Drain).count() == 0:
        for i in range(40):
            _, base_name, blat, blng = SIM_NODES[i % len(SIM_NODES)]
            dlat = rng.uniform(-600, 600) / 111320.0
            dlng = rng.uniform(-600, 600) / (111320.0 * math.cos(math.radians(blat)))
            days_ago = rng.randint(5, 110)
            db.add(
                Drain(
                    id=f"DRAIN-{i+1:03d}",
                    name=f"{base_name} Drain #{i+1}",
                    lat=blat + dlat,
                    lng=blng + dlng,
                    ward=base_name,
                    last_cleaned_at=now - timedelta(days=days_ago),
                    repeat_blockages=rng.randint(0, 5),
                    waste_hotspot=round(rng.uniform(0.1, 0.95), 2),
                    is_simulated=True,
                )
            )

    # 8 historical verified work orders
    if db.query(WorkOrder).count() == 0:
        for i in range(8):
            nid, name, _, _ = SIM_NODES[i % len(SIM_NODES)]
            created = now - timedelta(days=10 - i, hours=2)
            cleared = created + timedelta(minutes=35 + i * 5)
            verified = cleared + timedelta(seconds=25)
            db.add(
                WorkOrder(
                    node_id=nid,
                    title=f"Clear silt & plastic at {name}",
                    status="verified",
                    assignee=f"Crew-{(i % 3) + 1}",
                    notes="Routine pre-monsoon desilting verified by hydraulic signature.",
                    created_at=created,
                    cleared_at=cleared,
                    verified_at=verified,
                    verification={
                        "method": "hydraulic",
                        "z_peak": round(5.5 + rng.uniform(0.2, 2.0), 2),
                        "z_after": round(0.4 + rng.uniform(0.0, 0.5), 2),
                        "window_s": 90,
                    },
                    is_simulated=True,
                )
            )

    # 6 citizen reports
    if db.query(CitizenReport).count() == 0:
        samples = [
            ("Water pooling near bus stop after evening shower", "open"),
            ("Plastic bags blocking storm grate", "resolved"),
            ("Slow drainage outside market lane", "reopened"),
            ("Overflowing manhole cover near junction", "open"),
            ("Mud and construction debris in side drain", "resolved"),
            ("Stagnant water along service road", "open"),
        ]
        for i, (desc, st) in enumerate(samples):
            _, _, blat, blng = SIM_NODES[i % len(SIM_NODES)]
            db.add(
                CitizenReport(
                    lat=blat + rng.uniform(-0.004, 0.004),
                    lng=blng + rng.uniform(-0.004, 0.004),
                    description=desc,
                    status=st,
                    created_at=now - timedelta(days=3 - (i % 3)),
                    resolved_at=(now - timedelta(days=1)) if st == "resolved" else None,
                    reopened_count=1 if st == "reopened" else 0,
                    is_simulated=True,
                )
            )

    db.commit()
