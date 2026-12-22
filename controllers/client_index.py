from contextlib import closing

from app import app
from flask import render_template, request, session, redirect, url_for, jsonify
from utils import get_db_connection
from models.client_index_model import (get_catalog, get_clients, get_products, get_filtred,
    get_filters_producer, get_filters_type, insert_systems, validate_systems, customer_car)


@app.route('/', methods=['GET', 'POST'])
def index():
    with closing(get_db_connection()) as conn:
        session.setdefault('client_id', 1)
        if request.method == 'POST':
            try:
                data = request.get_json(silent=True)
                validate_systems(conn, data)
                customer_car(conn, session['client_id'])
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
                session.pop('data', None)
        elif request.values.get('itemName'):
            df_catalog = get_products(conn, request.args['itemName'])
        elif request.values.get('filter'):
            df_catalog = get_filtred(conn, request.args.getlist('producer'), request.args.getlist('name'))
        return render_template('client_index.html', client_id=session['client_id'],
            combo_box=df_clients, catalog=df_catalog, producers=get_filters_producer(conn),
            device_types=get_filters_type(conn))


@app.route('/buy', methods=['POST'])
def buy_systems():
    with closing(get_db_connection()) as conn:
        try:
            insert_systems(conn, session.get('client_id', 1), request.get_json(silent=True))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
    return jsonify(ok=True)
