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


def test_purchase(client, database):
    device = selected_device(database)
    client.get('/')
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
        slot = conn.execute("SELECT schedule_id FROM work_schedule WHERE date(schedule_date) >= date('now','localtime') AND is_free = 1 LIMIT 1").fetchone()[0]
    client.get('/')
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
