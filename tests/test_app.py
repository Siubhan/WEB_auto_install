"""Regression tests against a temporary copy of the course database."""
import shutil
import sqlite3
from pathlib import Path

import pytest

from app import app


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "demo.db"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "supplies.db", path)
    # Tests do not use or display the original contact information.
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE client SET fullname = 'Клиент ' || client_id, phone = '0' || printf('%010d', client_id)")
        conn.execute("UPDATE specialist SET fullname = 'Мастер ' || specialist_id, phone = '1' || printf('%010d', specialist_id)")
        conn.execute("UPDATE box SET address = 'Бокс ' || box_id")
    monkeypatch.setenv("DATABASE_PATH", str(path))
    app.config.update(TESTING=True)
    return path


@pytest.fixture
def client(database):
    return app.test_client()


@pytest.mark.parametrize('url', ['/', '/schedule', '/install', '/new_client', '/installer_schedule', '/installer_sales'])
def test_all_pages_render(client, url):
    response = client.get(url)
    assert response.status_code == 200
    assert b'/static/CSS/style.css' in response.data
    assert b'<main id="main"' in response.data
    assert b"built-in method" not in response.data


def test_filter_and_search(client, database):
    with sqlite3.connect(database) as conn:
        producer = conn.execute("SELECT producer FROM devices LIMIT 1").fetchone()[0]
    assert client.get('/', query_string={'filter':'1','producer':producer}).status_code == 200
    assert client.get('/', query_string={'filter':'1'}).status_code == 200
    response = client.get('/', query_string={'filter':'1','producer':"unknown ' value"})
    assert response.status_code == 200
    assert b'data-product-id=' not in response.data
    assert client.get('/', query_string={'itemName':'XYZ no result'}).status_code == 200


def selected_device(database):
    with sqlite3.connect(database) as conn:
        return conn.execute('SELECT device_id FROM devices WHERE availble > 0 LIMIT 1').fetchone()[0]


def choose_car(client,database):
    client.get('/')
    with sqlite3.connect(database) as conn:
        car_id=conn.execute('SELECT client_car_id FROM client_cars WHERE client_id=1 ORDER BY client_car_id LIMIT 1').fetchone()[0]
    assert client.get('/',query_string={'car':'1','car_id':car_id}).status_code==200
    return car_id


def test_purchase(client, database):
    device = selected_device(database)
    choose_car(client,database)
    with sqlite3.connect(database) as conn:
        before = conn.execute('SELECT count(*) FROM mount').fetchone()[0]
    assert client.post('/buy', json=[{'Артикул':device,'Количество':1}]).status_code == 200
    assert client.post('/buy', json=[{'Артикул':device,'Количество':0}]).status_code == 400
    with sqlite3.connect(database) as conn:
        assert conn.execute('SELECT count(*) FROM mount').fetchone()[0] == before + 1
        assert conn.execute('SELECT quantity FROM equipment ORDER BY equipment_id DESC LIMIT 1').fetchone()[0] == 1
    assert client.get('/install').status_code == 200


def test_schedule_and_duplicate_rejected(client, database):
    device = selected_device(database)
    assert client.get('/schedule').status_code == 200
    with sqlite3.connect(database) as conn:
        slot = conn.execute("SELECT schedule_id FROM work_schedule WHERE box_id=1 AND schedule_date > date('now','localtime') AND is_free=1 ORDER BY schedule_date,work_hour LIMIT 1").fetchone()[0]
    choose_car(client,database)
    cart = [{'Артикул':device,'Количество':1}]
    assert client.post('/', json=cart).status_code == 302
    assert client.post('/schedule', json={'id':slot}).status_code == 302
    assert client.post('/', json=cart).status_code == 302
    assert client.post('/schedule', json={'id':slot}).status_code == 409
    with sqlite3.connect(database) as conn:
        assert conn.execute('SELECT is_free FROM work_schedule WHERE schedule_id = ?', (slot,)).fetchone()[0] == 0


def test_create_client(client, database):
    data = {'client_name':'Тестовый клиент','client_phone':'99999999999','client_partner':'on'}
    assert client.post('/new_client_post', data=data).status_code == 302
    assert client.post('/new_client_post', data=data).status_code == 409
    with sqlite3.connect(database) as conn:
        assert conn.execute('SELECT is_partner FROM client WHERE phone = ?', (data['client_phone'],)).fetchone()[0] == 1

def test_schedule_generation_idempotent(client, database):
    assert client.get('/schedule').status_code == 200
    with sqlite3.connect(database) as conn:
        count = conn.execute("SELECT count(*) FROM work_schedule").fetchone()[0]
        assert conn.execute("SELECT count(*) FROM work_schedule WHERE is_free=1 AND date(schedule_date)>=date('now','localtime')").fetchone()[0] > 0
    assert client.get('/installer_schedule').status_code == 200
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM work_schedule").fetchone()[0] == count


def order_action(client,order_id,action):
    client.get('/installer_sales')
    with client.session_transaction() as session:
        csrf=session['_csrf']
    return client.post(f'/installer/orders/{order_id}/action',data={'action':action,'csrf_token':csrf})


def new_install(client,database,qty=2):
    device=selected_device(database)
    car=choose_car(client,database)
    client.get('/schedule')
    with sqlite3.connect(database) as conn:
        slot=conn.execute("""SELECT schedule_id FROM work_schedule WHERE box_id=1 AND schedule_date>date('now','localtime')
                             AND work_hour='10:00' ORDER BY schedule_date LIMIT 1""").fetchone()[0]
        stock=conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]
    assert client.post('/',json=[{'Артикул':device,'Количество':qty}]).status_code==302
    assert client.post('/schedule',json={'id':slot}).status_code==302
    with sqlite3.connect(database) as conn:
        order=conn.execute("SELECT max(mount_id) FROM mount").fetchone()[0]
        assert conn.execute("SELECT client_car_id,duration_minutes FROM mount WHERE mount_id=?",(order,)).fetchone()==(car,qty*60)
        assert conn.execute("SELECT count(*) FROM mount_slots WHERE mount_id=? AND active=1",(order,)).fetchone()[0]==qty
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock-qty
    return order,device,slot,stock


def test_two_slot_install_cancel_and_rebook(client,database):
    order,device,slot,stock=new_install(client,database)
    cart=[{'Артикул':device,'Количество':2}]
    assert client.post('/',json=cart).status_code==302
    assert client.post('/schedule',json={'id':slot}).status_code==409
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock-2
    assert order_action(client,order,'cancel').status_code==302
    assert order_action(client,order,'cancel').status_code==302
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock
        assert conn.execute("SELECT count(*) FROM mount_slots WHERE mount_id=? AND active=0",(order,)).fetchone()[0]==2
        assert conn.execute("SELECT count(*) FROM history_mount WHERE mount_id=? AND status_id=8",(order,)).fetchone()[0]==1
    assert client.post('/schedule',json={'id':slot}).status_code==302


def test_staff_install_workflow(client,database):
    order,device,_,stock=new_install(client,database)
    assert client.post(f'/installer/orders/{order}/action',data={'action':'complete'}).status_code==403
    assert order_action(client,order,'complete').status_code==302 # can't skip start
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT status_id FROM mount WHERE mount_id=?",(order,)).fetchone()[0]==1
    order_action(client,order,'start')
    order_action(client,order,'complete')
    order_action(client,order,'cancel')
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT status_id,stock_reserved FROM mount WHERE mount_id=?",(order,)).fetchone()==(3,0)
        assert conn.execute("SELECT status_id FROM history_mount WHERE mount_id=? ORDER BY history_id",(order,)).fetchall()==[(1,),(7,),(3,)]
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock-2


def test_staff_purchase_issue(client,database):
    choose_car(client,database)
    device=selected_device(database)
    with sqlite3.connect(database) as conn:
        stock=conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]
    assert client.post('/buy',json=[{'Артикул':device,'Количество':1}]).status_code==200
    with sqlite3.connect(database) as conn:
        order=conn.execute("SELECT max(mount_id) FROM mount").fetchone()[0]
    order_action(client,order,'prepare')
    order_action(client,order,'issue')
    order_action(client,order,'issue')
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT status_id,stock_reserved FROM mount WHERE mount_id=?",(order,)).fetchone()==(5,0)
        assert conn.execute("SELECT status_id FROM history_mount WHERE mount_id=? ORDER BY history_id",(order,)).fetchall()==[(2,),(4,),(5,)]
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock-1


def test_reject_foreign_car_and_insufficient_stock(client,database):
    client.get('/')
    with sqlite3.connect(database) as conn:
        foreign=conn.execute('SELECT client_car_id FROM client_cars WHERE client_id<>1 LIMIT 1').fetchone()[0]
        device=conn.execute('SELECT device_id FROM devices WHERE availble>0 LIMIT 1').fetchone()[0]
        conn.execute('UPDATE devices SET availble=1 WHERE device_id=?',(device,))
        before=conn.execute('SELECT count(*) FROM mount').fetchone()[0]
    with client.session_transaction() as session:
        session['car_id']=foreign
    assert client.post('/buy',json=[{'Артикул':device,'Количество':1}]).status_code==400
    choose_car(client,database)
    assert client.post('/buy',json=[{'Артикул':device,'Количество':2}]).status_code==400
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM mount").fetchone()[0]==before
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==1


def test_migration_preserves_existing_orders(client,database):
    with sqlite3.connect(database) as conn:
        before={t:conn.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('mount','equipment','work_schedule','client')}
    client.get('/');client.get('/')
    with sqlite3.connect(database) as conn:
        assert conn.execute('PRAGMA user_version').fetchone()[0]==1
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
        assert {t:conn.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in before}==before
        assert conn.execute('SELECT count(*) FROM mount_slots').fetchone()[0]==conn.execute('SELECT count(*) FROM mount WHERE schedule_id IS NOT NULL').fetchone()[0]
        plan=conn.execute('EXPLAIN QUERY PLAN SELECT * FROM work_schedule WHERE box_id=1 AND schedule_date>=? ORDER BY schedule_date,work_hour',('2026-01-01',)).fetchall()
        assert any('ux_schedule_slot' in row[3] and 'SEARCH' in row[3] for row in plan)


def test_empty_schema_is_compatible():
    from db_inits.init_db import init_db
    from db_inits.migrate import migrate
    with sqlite3.connect(':memory:') as conn:
        conn.executescript(init_db)
        migrate(conn)
        migrate(conn)
        assert conn.execute('PRAGMA user_version').fetchone()[0]==1
        assert {'quantity','unit_price','installation_price'} <= {r[1] for r in conn.execute('PRAGMA table_info(equipment)')}


def test_overlapping_and_end_of_day_rejected(client,database):
    order,device,slot,stock=new_install(client,database)
    with sqlite3.connect(database) as conn:
        box,day=conn.execute('SELECT box_id,schedule_date FROM work_schedule WHERE schedule_id=?',(slot,)).fetchone()
        overlap=conn.execute("SELECT schedule_id FROM work_schedule WHERE box_id=? AND schedule_date=? AND work_hour='11:00'",(box,day)).fetchone()[0]
        late=conn.execute("SELECT schedule_id FROM work_schedule WHERE box_id=? AND schedule_date=? AND work_hour='17:00'",(box,day)).fetchone()[0]
    assert client.post('/',json=[{'Артикул':device,'Количество':2}]).status_code==302
    assert client.post('/schedule',json={'id':overlap}).status_code==409
    assert client.post('/schedule',json={'id':late}).status_code==409
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT availble FROM devices WHERE device_id=?",(device,)).fetchone()[0]==stock-2
        assert conn.execute("SELECT max(mount_id) FROM mount").fetchone()[0]==order


def test_concurrent_bookings_same_slot(client,database):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from models.client_schedule_model import enroll_install
    from utils import get_db_connection
    car=choose_car(client,database)
    client.get('/schedule')
    device=selected_device(database)
    with sqlite3.connect(database) as conn:
        slot=conn.execute("SELECT schedule_id FROM work_schedule WHERE box_id=1 AND schedule_date>date('now','localtime') ORDER BY schedule_date,work_hour LIMIT 1").fetchone()[0]
        stock=conn.execute('SELECT availble FROM devices WHERE device_id=?',(device,)).fetchone()[0]
        before=conn.execute('SELECT count(*) FROM mount').fetchone()[0]
    barrier=Barrier(2)
    def attempt():
        conn=get_db_connection()
        try:
            barrier.wait(timeout=5)
            try:
                enroll_install(conn,{'id':slot},1,[{'Артикул':device,'Количество':1}],car,1)
                return True
            except ValueError:
                return False
        finally:
            conn.close()
    with ThreadPoolExecutor(2) as pool:
        outcomes=list(pool.map(lambda _: attempt(),range(2)))
    assert sorted(outcomes)==[False,True]
    with sqlite3.connect(database) as conn:
        assert conn.execute('SELECT count(*) FROM mount').fetchone()[0]==before+1
        assert conn.execute('SELECT availble FROM devices WHERE device_id=?',(device,)).fetchone()[0]==stock-1


def test_sale_cancel_releases_stock_once(client,database):
    choose_car(client,database)
    device=selected_device(database)
    with sqlite3.connect(database) as conn:
        stock=conn.execute('SELECT availble FROM devices WHERE device_id=?',(device,)).fetchone()[0]
    assert client.post('/buy',json=[{'Артикул':device,'Количество':1}]).status_code==200
    with sqlite3.connect(database) as conn:
        order=conn.execute('SELECT max(mount_id) FROM mount').fetchone()[0]
    order_action(client,order,'cancel')
    order_action(client,order,'cancel')
    with sqlite3.connect(database) as conn:
        assert conn.execute('SELECT availble FROM devices WHERE device_id=?',(device,)).fetchone()[0]==stock
        assert conn.execute('SELECT status_id FROM mount WHERE mount_id=?',(order,)).fetchone()[0]==8


def test_cart_validation_one_select(client,database):
    from models.client_index_model import validate_systems
    from utils import get_db_connection
    client.get('/')
    conn=get_db_connection()
    try:
        ids=[r[0] for r in conn.execute('SELECT device_id FROM devices WHERE availble>0 LIMIT 5')]
        sql=[]
        conn.set_trace_callback(sql.append)
        products=validate_systems(conn,[{'Артикул':i,'Количество':1} for i in ids])
        assert len(products)==5
        assert len([s for s in sql if s.strip().upper().startswith('SELECT')])==1
    finally:
        conn.close()


def test_migration_rolls_back_duplicate_slots(database):
    from db_inits.migrate import migrate
    with sqlite3.connect(database) as conn:
        conn.execute("""INSERT INTO work_schedule(box_id,schedule_date,work_hour,is_free)
            SELECT box_id,schedule_date,work_hour,is_free FROM work_schedule LIMIT 1""")
    with sqlite3.connect(database) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            migrate(conn)
        assert conn.execute("PRAGMA user_version").fetchone()[0]==0
        assert 'duration_minutes' not in {r[1] for r in conn.execute('PRAGMA table_info(type_device)')}
