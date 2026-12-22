from contextlib import closing
import hmac

from app import app
from flask import render_template, request, session, redirect, url_for, jsonify, abort
from utils import get_db_connection
from models.client_index_model import (get_catalog, get_clients, get_products, get_filtred,
    get_filters_producer, get_filters_type, insert_systems, validate_systems, customer_car, customer_cars, car_models)


def select_car(conn):
    cars = customer_cars(conn, session['client_id'])
    selected = session.get('car_id')
    if selected not in {row[0] for row in cars}:
        selected=cars[0][0] if len(cars)==1 else None
        session['car_id']=selected
    return cars,selected


@app.route('/', methods=['GET', 'POST'])
def index():
    with closing(get_db_connection()) as conn:
        session.setdefault('client_id', 1)
        if request.method == 'POST':
            try:
                data = request.get_json(silent=True)
                validate_systems(conn, data)
                customer_car(conn, session['client_id'],session.get('car_id'))
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            session['data'] = data
            return redirect(url_for('set_schedule'), code=302)
        df_catalog = get_catalog(conn)
        df_clients = get_clients(conn)
        if request.values.get('client'):
            client_id = request.args.get('client_id', type=int)
            if client_id in set(df_clients['client_id']):
                session['client_id'] = client_id
                session.pop('data', None);session.pop('car_id',None)
        elif request.values.get('car'):
            try:
                session['car_id']=customer_car(conn,session['client_id'],request.args.get('car_id',type=int))
            except ValueError:
                session.pop('car_id',None)
        elif request.values.get('itemName'):
            df_catalog = get_products(conn, request.args['itemName'])
        elif request.values.get('filter'):
            df_catalog = get_filtred(conn, request.args.getlist('producer'), request.args.getlist('name'))
        cars,car_id=select_car(conn)
        return render_template('client_index.html', client_id=session['client_id'],
            combo_box=df_clients, catalog=df_catalog, producers=get_filters_producer(conn),
            device_types=get_filters_type(conn), cars=cars, car_id=car_id, car_models=car_models(conn))


@app.route('/client/car', methods=['POST'])
def add_car():
    expected=session.get("_csrf")
    if not expected or not hmac.compare_digest(expected,request.form.get("csrf_token","")):
        abort(403)
    with closing(get_db_connection()) as conn:
        client_id=session.get('client_id',1)
        model_id=request.form.get('model_id',type=int)
        if not conn.execute("SELECT 1 FROM car_models WHERE model_id=?",(model_id,)).fetchone():
            return jsonify(error="Выберите модель автомобиля."),400
        with conn:
            cur=conn.execute("INSERT INTO client_cars(client_id,model_id) VALUES (?,?)",(client_id,model_id))
            session['car_id']=cur.lastrowid
    return redirect(url_for('index'))


@app.route('/buy', methods=['POST'])
def buy_systems():
    with closing(get_db_connection()) as conn:
        try:
            insert_systems(conn, session.get('client_id', 1), request.get_json(silent=True), session.get('car_id'))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
    return jsonify(ok=True)
