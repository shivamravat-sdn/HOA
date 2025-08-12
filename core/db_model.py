from flask_sqlalchemy import SQLAlchemy
import datetime
import json
# from app import db
# from app.app import app
db = SQLAlchemy()

# class hoa_ddocument_info(db.Model):
#     id = db.Column(db.Integer, primary_key=True)
#     community_name = db.Column(db.String())
#     document_info = db.Column(db.JSON())
#     is_delete = db.Column(db.Boolean)
#     rule_regulation_text = db.Column(db.JSON())
#     create_date = db.Column(db.Date, default=datetime.date.today)

class assistant_bot_history(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String())
    history = db.Column(db.String())

class auth_user(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.String())
    client_secret = db.Column(db.String())

