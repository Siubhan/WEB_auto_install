from contextlib import closing
from app import app
from flask import render_template, request, redirect, url_for, session, jsonify
from utils import get_db_connection
from models.client_schedule_model import get_boxes, get_schedule_box, ensure_schedule, enroll_install, possible_starts
from models.client_index_model import get_clients, customer_car, validate_systems, quote
from controllers.client_index import select_car


@app.route('/schedule', methods=['GET', 'POST'])
def set_schedule():
    with closing(get_db_connection()) as conn:
        session.setdefault('client_id', 1)
        session.setdefault('box_id', 1)
        if request.method == 'POST':
            try:
                enroll_install(conn, request.get_json(silent=True), session['client_id'], session.get('data'),
                               session.get('car_id'),session['box_id'])
            except ValueError as exc:
                return jsonify(error=str(exc)), 409
            session.pop('data', None)
            return redirect(url_for('set_install'))
        df_clients, df_boxes = get_clients(conn), get_boxes(conn)
        if request.values.get('fullname'):
            client_id = request.args.get('client_id', type=int)
            if client_id in set(df_clients['client_id']):
                session['client_id'] = client_id
                session.pop('data', None);session.pop('car_id',None)
        if request.values.get('address'):
            box_id = request.args.get('box_id', type=int)
            if box_id in set(df_boxes['box_id']):
                session['box_id'] = box_id
        if request.values.get('car'):
            try:
                session['car_id']=customer_car(conn,session['client_id'],request.args.get('car_id',type=int))
            except ValueError:
                session.pop('car_id',None)
        cars,car_id=select_car(conn)
        ensure_schedule(conn)
        df_schedule = get_schedule_box(conn, session['box_id'])
        df_dates = df_schedule[['schedule_date']].drop_duplicates()
        order_quote=None;allowed=set();error=None
        if session.get('data'):
            try:
                products=validate_systems(conn,session['data'])
                order_quote=quote(products)
                if car_id is not None:
                    allowed=possible_starts(df_schedule,order_quote['duration'])
            except ValueError as exc:
                error=str(exc)
        return render_template('client_schedule.html', client_id=session['client_id'], box_id=session['box_id'],
            combo_box=df_clients, boxes=df_boxes, schedule=df_schedule, dates=df_dates, cars=cars, car_id=car_id,
            order_quote=order_quote, allowed=allowed, error=error)
