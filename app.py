import os
import secrets

from flask import Flask, session

app = Flask(__name__)
# Set FLASK_SECRET_KEY for a persistent deployment. For local demos, use an
# ephemeral random key instead of publishing a static session signing secret.
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)

@app.context_processor
def csrf_context():
    return {"csrf_token": session.setdefault("_csrf", secrets.token_urlsafe(24))}


@app.template_filter("rubles")
def rubles(value):
    amount = float(value)
    return (f"{amount:,.0f}" if amount.is_integer() else f"{amount:,.2f}").replace(",", " ").replace(".", ",")


import controllers.client_index
import controllers.client_new
import controllers.client_installs
import controllers.client_schedule
import controllers.installer_sell
import controllers.installer_schedule
