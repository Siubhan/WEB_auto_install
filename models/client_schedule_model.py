import pandas
from datetime import date, timedelta
from models.client_index_model import customer_car, validate_systems


def get_boxes(conn):
    return pandas.read_sql("SELECT box_id, address FROM box", conn)


def get_schedule(conn):
    return pandas.read_sql("SELECT schedule_id, box_id, schedule_date, work_hour, is_free FROM work_schedule ORDER BY schedule_date, work_hour", conn)


def ensure_schedule(conn):
    """Populate five upcoming workdays without replacing stored bookings."""
    days, current = [], date.today()
    while len(days) < 5:
        if current.weekday() < 5:
            days.append(current.isoformat())
        current += timedelta(days=1)
    with conn:
        for (box_id,) in conn.execute("SELECT box_id FROM box").fetchall():
            rows = [(box_id, day, f"{hour:02}:00", box_id, day, f"{hour:02}:00")
                    for day in days for hour in range(10, 18)]
            conn.executemany("""
                INSERT INTO work_schedule(box_id,schedule_date,work_hour,is_free)
                SELECT ?,?,?,1
                WHERE NOT EXISTS (SELECT 1 FROM work_schedule
                                  WHERE box_id=? AND schedule_date=? AND work_hour=?)
            """, rows)


def get_schedule_box(conn, box_id):
    return pandas.read_sql("SELECT schedule_id, box_id, schedule_date, work_hour, is_free FROM work_schedule WHERE box_id = ? AND date(schedule_date) >= date('now','localtime') ORDER BY schedule_date, work_hour", conn, params=(box_id,))


def get_dates(conn):
    return pandas.read_sql("SELECT DISTINCT schedule_date FROM work_schedule ORDER BY schedule_date", conn)


def enroll_install(conn, time_id, client_id, equipment):
    if not isinstance(time_id, dict) or type(time_id.get('id')) is not int:
        raise ValueError("Выберите время установки.")
    validate_systems(conn, equipment)
    car_id = customer_car(conn, client_id)
    with conn:
        cur = conn.execute("UPDATE work_schedule SET is_free = 0 WHERE schedule_id = ? AND is_free = 1 AND date(schedule_date) >= date('now','localtime')", (time_id['id'],))
        if cur.rowcount != 1:
            raise ValueError("Это время уже занято.")
        cur = conn.execute("INSERT INTO mount(client_car_id, schedule_id, status_id) VALUES (?,?,1)", (car_id, time_id['id']))
        conn.executemany("INSERT INTO equipment(device_id,mount_id,quantity,is_to_mount) VALUES (?,?,?,1)",
                         [(item['Артикул'], cur.lastrowid, item['Количество']) for item in equipment])
