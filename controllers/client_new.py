import sqlite3
from contextlib import closing
from app import app
from flask import render_template, request, redirect, url_for, session
from models.client_index_model import create_new_client, car_models
from utils import get_db_connection


@app.route('/new_client', methods=['GET'])
def new_client_get():
    with closing(get_db_connection()) as conn:
        return render_template("new_client.html",car_models=car_models(conn))


@app.route('/new_client_post', methods=['POST'])
def new_client_post():
    name=request.form.get("client_name","").strip()
    phone=request.form.get("client_phone","").strip()
    partner=request.form.get("client_partner")=="on"
    model_id=request.form.get("model_id",type=int)
    with closing(get_db_connection()) as conn:
        models=car_models(conn)
        if not name or len(name)>100 or len(phone)!=11 or not phone.isascii() or not phone.isdigit():
            return render_template("new_client.html",error="Введите ФИО и телефон из 11 цифр.",car_models=models),400
        if model_id is not None and model_id not in {row[0] for row in models}:
            return render_template("new_client.html",error="Выберите модель автомобиля.",car_models=models),400
        try:
            inserted_id=create_new_client(conn,name,phone,partner,model_id)
        except sqlite3.IntegrityError:
            return render_template("new_client.html",error="Клиент с таким телефоном уже существует.",car_models=models),409
    session["client_id"]=inserted_id
    session.pop("data",None);session.pop("car_id",None)
    return redirect(url_for("index"))
