"""ORM models: accounts."""

from flask_login import UserMixin

from .base import db


class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    sleep_alert_preferences = db.Column(db.Text, nullable=True)
    sleep_alerts_read = db.Column(db.Text, nullable=True)
