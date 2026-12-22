import pandas
from datetime import date, datetime, timedelta
from models.client_index_model import customer_car, validate_systems, reserve_stock, add_equipment, record_status, quote


def get_boxes(conn):
    return pandas.read_sql("SELECT box_id, address FROM box", conn)


def ensure_schedule(conn):
    days, current = [], date.today()
    while len(days) < 5:
        if current.weekday() < 5:
            days.append(current.isoformat())
        current += timedelta(days=1)
    # Check first without taking a write lock on every calendar read.
    boxes=[r[0] for r in conn.execute("SELECT box_id FROM box")]
    existing=set(conn.execute("SELECT box_id,schedule_date,work_hour FROM work_schedule WHERE schedule_date>=? AND schedule_date<=?",
                              (days[0],days[-1])).fetchall())
    missing=[(box,day,f"{hour:02}:00") for box in boxes for day in days for hour in range(10,18)
             if (box,day,f"{hour:02}:00") not in existing]
    if missing:
        with conn:
            conn.executemany("""INSERT INTO work_schedule(box_id,schedule_date,work_hour,is_free)
                VALUES (?,?,?,1) ON CONFLICT(box_id,schedule_date,work_hour) DO NOTHING""",missing)


def get_schedule_box(conn, box_id):
    return pandas.read_sql("""SELECT schedule_id, box_id, schedule_date, work_hour, is_free FROM work_schedule
        WHERE box_id = ? AND schedule_date >= ? ORDER BY schedule_date, work_hour""",
        conn, params=(box_id,date.today().isoformat()))


def required_slots(minutes):
    return max(1,(minutes + 59)//60)


def parse_start(day,hour):
    return datetime.fromisoformat(f"{day}T{hour}")


def possible_starts(schedule, minutes, now=None):
    now=now or datetime.now()
    rows={(row.schedule_date, row.work_hour):(int(row.schedule_id),bool(row.is_free))
          for row in schedule.itertuples(index=False)}
    allowed=set()
    for (day,hour),(sid,free) in rows.items():
        start=parse_start(day,hour)
        if not free or start <= now:
            continue
        block=[(day,(start+timedelta(hours=i)).strftime("%H:%M")) for i in range(required_slots(minutes))]
        if all(key in rows and rows[key][1] for key in block):
            allowed.add(sid)
    return allowed


def enroll_install(conn, time_id, client_id, equipment, car_id=None, box_id=None):
    if not isinstance(time_id, dict) or type(time_id.get('id')) is not int:
        raise ValueError("Выберите время установки.")
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        car_id=customer_car(conn,client_id,car_id)
        products=validate_systems(conn,equipment)
        minutes=quote(products)['duration']
        start=conn.execute("SELECT box_id,schedule_date,work_hour FROM work_schedule WHERE schedule_id=?",(time_id['id'],)).fetchone()
        if start is None or (box_id is not None and start[0]!=box_id):
            raise ValueError("Время не относится к выбранному боксу.")
        box,day,hour=start
        start_dt=parse_start(day,hour)
        if start_dt <= datetime.now():
            raise ValueError("Нельзя записаться на прошедшее время.")
        hours=[(start_dt+timedelta(hours=i)).strftime("%H:%M") for i in range(required_slots(minutes))]
        marks=",".join("?" for _ in hours)
        rows=conn.execute(f"""SELECT schedule_id,work_hour,is_free FROM work_schedule
                WHERE box_id=? AND schedule_date=? AND work_hour IN ({marks})""",(box,day,*hours)).fetchall()
        found={h:(sid,free) for sid,h,free in rows}
        if not all(h in found and found[h][1] for h in hours):
            raise ValueError("Недостаточно свободного времени подряд.")
        ids=[found[h][0] for h in hours]
        marks=",".join("?" for _ in ids)
        cur=conn.execute(f"UPDATE work_schedule SET is_free=0 WHERE is_free=1 AND schedule_id IN ({marks})",ids)
        if cur.rowcount != len(ids):
            raise ValueError("Выбранное время уже занято.")
        reserve_stock(conn,products)
        cur=conn.execute("""INSERT INTO mount(client_car_id,schedule_id,status_id,duration_minutes,stock_reserved,date_mount,time_mount)
                         VALUES (?,?,1,?,1,?,?)""",(car_id,time_id['id'],minutes,day,hour))
        mount_id=cur.lastrowid
        conn.executemany("INSERT INTO mount_slots(mount_id,schedule_id) VALUES (?,?)",[(mount_id,sid) for sid in ids])
        add_equipment(conn,mount_id,products,True)
        record_status(conn,mount_id,1)
    return mount_id
