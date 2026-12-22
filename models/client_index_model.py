import pandas


CATALOG = """
SELECT device_id, td.name, devices.name, price, availble, producer, price_mount
FROM devices INNER JOIN type_device td ON td.type_id = devices.type_id
"""


def get_clients(conn):
    return pandas.read_sql("SELECT * FROM client", conn)


def get_catalog(conn):
    return pandas.read_sql(CATALOG, conn)


def get_products(conn, item):
    return pandas.read_sql(CATALOG + " WHERE lower(devices.name) LIKE :item", conn,
                           params={"item": "%" + item.lower() + "%"})


def get_filtred(conn, prod, prod_type):
    clauses, params = [], []
    for column, values in (("producer", prod), ("td.name", prod_type)):
        if values:
            clauses.append(column + " IN (" + ",".join("?" for _ in values) + ")")
            params.extend(values)
    sql = CATALOG + (" WHERE " + " AND ".join(clauses) if clauses else "")
    return pandas.read_sql(sql, conn, params=params)


def get_filters_producer(conn):
    return pandas.read_sql("SELECT DISTINCT producer FROM devices ORDER BY producer", conn)


def get_filters_type(conn):
    return pandas.read_sql("SELECT name FROM type_device ORDER BY name", conn)


def create_new_client(conn, name, phone, partner):
    with conn:
        cur = conn.execute("INSERT INTO client(fullname, phone, is_partner) VALUES (?, ?, ?)",
                           (name, phone, bool(partner)))
    return cur.lastrowid


def customer_car(conn, client_id):
    row = conn.execute("SELECT client_car_id FROM client_cars WHERE client_id = ? LIMIT 1", (client_id,)).fetchone()
    if row is None:
        raise ValueError("Для этого клиента не зарегистрирован автомобиль.")
    return row[0]


def validate_systems(conn, systems):
    if not isinstance(systems, list) or not systems or len(systems) > 102:
        raise ValueError("Добавьте устройства в корзину.")
    seen = set()
    for item in systems:
        if not isinstance(item, dict) or set(item) != {"Артикул", "Количество"}:
            raise ValueError("Некорректный состав заказа.")
        device_id, qty = item["Артикул"], item["Количество"]
        if type(device_id) is not int or type(qty) is not int or not 1 <= qty <= 100 or device_id in seen:
            raise ValueError("Некорректное количество.")
        seen.add(device_id)
        row = conn.execute("SELECT availble FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        if row is None or row[0] < qty:
            raise ValueError("Выбранного устройства недостаточно в наличии.")


def insert_systems(conn, client_id, systems):
    validate_systems(conn, systems)
    car_id = customer_car(conn, client_id)
    with conn:
        cur = conn.execute("INSERT INTO mount(status_id,client_car_id) VALUES (?,?)", (2, car_id))
        conn.executemany("INSERT INTO equipment(device_id,quantity,mount_id,is_to_mount) VALUES (?,?,?,0)",
                         [(item["Артикул"], item["Количество"], cur.lastrowid) for item in systems])
