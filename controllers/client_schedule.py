from contextlib import closing

from app import app
from flask import render_template, request, redirect, url_for, session, jsonify
from utils import get_db_connection
from models.client_schedule_model import get_boxes, get_schedule_box, ensure_schedule, enroll_install
from models.client_index_model import get_clients


@app.route('/schedule', methods=['GET', 'POST'])
def set_schedule():
    with closing(get_db_connection()) as conn:
        session.setdefault('client_id', 1)
        session.setdefault('box_id', 1)
        if request.method == 'POST':
            try:
                enroll_install(conn, request.get_json(silent=True), session['client_id'], session.get('data'))
            except ValueError as exc:
                return jsonify(error=str(exc)), 409
            session.pop('data', None)
            return redirect(url_for('set_install'))
        df_clients, df_boxes = get_clients(conn), get_boxes(conn)
        if request.values.get('fullname'):
            client_id = request.args.get('client_id', type=int)
            if client_id in set(df_clients['client_id']):
                session['client_id'] = client_id
                session.pop('data', None)
        if request.values.get('address'):
            box_id = request.args.get('box_id', type=int)
            if box_id in set(df_boxes['box_id']):
                session['box_id'] = box_id
        ensure_schedule(conn)
        df_schedule = get_schedule_box(conn, session['box_id'])
        df_dates = df_schedule[['schedule_date']].drop_duplicates()
        return render_template('client_schedule.html', client_id=session['client_id'], box_id=session['box_id'],
            combo_box=df_clients, boxes=df_boxes, schedule=df_schedule, dates=df_dates)
