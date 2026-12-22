import sqlite3
from contextlib import closing
from app import app
from flask import render_template, request, redirect, url_for, session
from models.client_index_model import create_new_client
from utils import get_db_connection


@app.route('/new_client', methods=['GET'])
def new_client_get():
    return render_template("new_client.html")


@app.route('/new_client_post', methods=['POST'])
def new_client_post():
    name = request.form.get("client_name", "").strip()
    phone = request.form.get("client_phone", "").strip()
    partner = request.form.get("client_partner") == "on"
    if not name or len(name) > 100 or len(phone) != 11 or not phone.isascii() or not phone.isdigit():
        return render_template("new_client.html", error="Введите ФИО и телефон из 11 цифр."), 400
    try:
        with closing(get_db_connection()) as conn:
            inserted_id = create_new_client(conn, name, phone, partner)
    except sqlite3.IntegrityError:
        return render_template("new_client.html", error="Клиент с таким телефоном уже существует."), 409
    session["client_id"] = inserted_id
    session.pop("data", None)
    return redirect(url_for("index"))
