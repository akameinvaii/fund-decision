from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Holding(db.Model):
    __tablename__ = "holdings"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    fund_code = db.Column(db.String(10), nullable=False)
    fund_name = db.Column(db.String(100), nullable=False)
    shares = db.Column(db.Float, nullable=False, default=0)
    avg_cost = db.Column(db.Float, nullable=False, default=0)
    purchase_date = db.Column(db.String(20), default="")

    def to_dict(self):
        return {
            "id": self.id,
            "fund_code": self.fund_code,
            "fund_name": self.fund_name,
            "shares": self.shares,
            "avg_cost": self.avg_cost,
            "purchase_date": self.purchase_date,
        }


class DecisionLog(db.Model):
    __tablename__ = "decision_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    fund_code = db.Column(db.String(10), nullable=False)
    signal = db.Column(db.String(20), nullable=False)
    current_drawdown = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "fund_code": self.fund_code,
            "signal": self.signal,
            "current_drawdown": self.current_drawdown,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }