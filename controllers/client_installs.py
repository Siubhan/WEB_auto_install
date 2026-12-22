from contextlib import closing
from app import app
from flask import render_template, request, session
from utils import get_db_connection
from models.client_installs_model import get_client_installs, get_client_purcases
from models.client_index_model import get_clients


@app.route('/install', methods=['GET'])
def set_install():
    with closing(get_db_connection()) as conn:
        df_clients = get_clients(conn)
        session.setdefault('client_id', 1)
        if request.values.get('fullname'):
            client_id = request.args.get('client_id', type=int)
            if client_id in set(df_clients['client_id']):
                session['client_id'] = client_id
                session.pop('data', None)
                session.pop('car_id', None)
        df_installs = get_client_installs(conn, session['client_id'])
        df_purcases = get_client_purcases(conn, session['client_id'])
        return render_template('client_installs.html', client_id=session['client_id'],
            combo_box=df_clients, title_purcases=['Устройства','Статус'], purcases=df_purcases,
            pur_names=df_purcases.keys()[1:], install_names=df_installs.keys()[1:],
            installs=df_installs, title_installs=['Машина','Устройства','Адрес','Дата','Время','Длительность','Статус'])
