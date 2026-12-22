import pandas

CATALOG = """
SELECT device_id, td.name, devices.name, price, availble, producer, price_mount
FROM devices INNER JOIN type_device td ON td.type_id = devices.type_id
"""


def get_clients(conn):
    return pandas.read_sql("SELECT client_id, fullname FROM client ORDER BY fullname", conn)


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


def car_models(conn):
    return conn.execute("""SELECT cm.model_id, cb.brand_name || ' ' || cm.model_name || ' ' || cm.model_year
                           FROM car_models cm JOIN car_brands cb ON cb.brand_id=cm.brand_id
                           ORDER BY cb.brand_name,cm.model_name,cm.model_year""").fetchall()


def create_new_client(conn, name, phone, partner, model_id=None):
    with conn:
        cur = conn.execute("INSERT INTO client(fullname, phone, is_partner) VALUES (?, ?, ?)",
                           (name, phone, bool(partner)))
        client_id = cur.lastrowid
        if model_id is not None:
            conn.execute("INSERT INTO client_cars(client_id,model_id) VALUES (?,?)", (client_id,model_id))
    return client_id


def customer_cars(conn, client_id):
    return conn.execute("""SELECT cc.client_car_id,cb.brand_name || ' ' || cm.model_name || ' ' || cm.model_year
        FROM client_cars cc JOIN car_models cm ON cm.model_id=cc.model_id
        JOIN car_brands cb ON cb.brand_id=cm.brand_id WHERE cc.client_id=? ORDER BY cc.client_car_id""",(client_id,)).fetchall()


def customer_car(conn, client_id, car_id=None):
    cars = customer_cars(conn,client_id)
    if car_id is None and len(cars) == 1:
        return cars[0][0]
    if car_id is None:
        raise ValueError("Выберите автомобиль клиента.")
    if type(car_id) is not int or car_id not in {row[0] for row in cars}:
        raise ValueError("Автомобиль не принадлежит выбранному клиенту.")
    return car_id


def validate_systems(conn, systems):
    if not isinstance(systems, list) or not systems or len(systems) > 102:
        raise ValueError("Добавьте устройства в корзину.")
    quantities = {}
    for item in systems:
        if not isinstance(item, dict) or set(item) != {"Артикул", "Количество"}:
            raise ValueError("Некорректный состав заказа.")
        device_id, qty = item["Артикул"], item["Количество"]
        if type(device_id) is not int or type(qty) is not int or not 1 <= qty <= 100 or device_id in quantities:
            raise ValueError("Некорректное количество.")
        quantities[device_id] = qty
    marks = ",".join("?" for _ in quantities)
    products = conn.execute(f"""SELECT d.device_id,d.name,d.availble,d.price,t.price_mount,t.duration_minutes
        FROM devices d JOIN type_device t ON t.type_id=d.type_id WHERE d.device_id IN ({marks})""",
        tuple(quantities)).fetchall()
    if len(products) != len(quantities):
        raise ValueError("Выбранное устройство не найдено.")
    result=[]
    for device_id,name,available,price,install_price,duration in products:
        qty=quantities[device_id]
        if available < qty:
            raise ValueError("Выбранного устройства недостаточно в наличии.")
        result.append(dict(id=device_id,name=name,qty=qty,price=price,install_price=install_price,duration=duration))
    return result


def quote(products):
    return dict(duration=sum(p['qty']*p['duration'] for p in products),
                devices=sum(p['qty']*p['price'] for p in products),
                installation=sum(p['qty']*p['install_price'] for p in products))


def reserve_stock(conn, products):
    cur=conn.executemany("UPDATE devices SET availble=availble-? WHERE device_id=? AND availble>=?",
                         [(p['qty'],p['id'],p['qty']) for p in products])
    if cur.rowcount != len(products):
        raise ValueError("Остатки изменились. Обновите корзину.")


def add_equipment(conn, mount_id, products, install):
    conn.executemany("""INSERT INTO equipment(device_id,quantity,mount_id,is_to_mount,unit_price,installation_price)
        VALUES (?,?,?,?,?,?)""",[(p['id'],p['qty'],mount_id,int(install),p['price'],p['install_price'] if install else 0)
                               for p in products])


def record_status(conn, mount_id, status):
    conn.execute("INSERT INTO history_mount(mount_id,status_id,time_update) VALUES (?,?,datetime('now'))",
                 (mount_id,status))


def insert_systems(conn, client_id, systems, car_id=None):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        car_id = customer_car(conn, client_id, car_id)
        products = validate_systems(conn, systems)
        reserve_stock(conn,products)
        cur = conn.execute("INSERT INTO mount(status_id,client_car_id,stock_reserved) VALUES (2,?,1)", (car_id,))
        mount_id = cur.lastrowid
        add_equipment(conn,mount_id,products,False)
        record_status(conn,mount_id,2)
    return mount_id
