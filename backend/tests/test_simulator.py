from app.db import SessionLocal, init_db
from app.engine.clock import ManualClock
from app.models import Alert, Area, CitizenReport, Drain, Node, WorkOrder
from app.seed import seed_all
from app.services.simulator import Simulator


def test_seed_and_scenarios():
    init_db()
    with SessionLocal() as db:
        seed_all(db)
        assert db.query(Node).filter(Node.is_simulated.is_(True)).count() == 12
        assert db.query(Drain).count() == 40
        assert db.query(Area).count() == 20
        assert db.query(WorkOrder).count() >= 8
        assert db.query(CitizenReport).count() >= 6

        sim_ids = [n.id for n in db.query(Node).filter(Node.is_simulated.is_(True)).all()]
        sim = Simulator(seed=42)
        clk = ManualClock()

        # 1. Rain surge -> zero blockage alerts
        sim.set_scenario("rain_surge", None, sim_ids)
        for _ in range(90):
            res = sim.step(db, clk.now(), dt_s=1.0)
            clk.advance(1)
            assert all(r["alert_level"] is None for r in res)

        # 2. Blockage on SIM-SILK -> warning/critical within 40s
        sim.set_scenario("blockage", "SIM-SILK", sim_ids)
        warned = False
        for _ in range(40):
            res = sim.step(db, clk.now(), dt_s=1.0)
            clk.advance(1)
            for r in res:
                if r["node_id"] == "SIM-SILK" and r["alert_level"] in ("warning", "critical"):
                    warned = True
        assert warned

        # 3. Reset then cloudburst -> at least 3 active alerts
        sim.set_scenario("reset", None, sim_ids)
        for _ in range(45):
            sim.step(db, clk.now(), dt_s=1.0)
            clk.advance(1)

        sim.set_scenario("cloudburst", None, sim_ids)
        for _ in range(60):
            sim.step(db, clk.now(), dt_s=1.0)
            clk.advance(1)

        active_alerts = db.query(Alert).filter(Alert.status != "resolved").count()
        assert active_alerts >= 3
