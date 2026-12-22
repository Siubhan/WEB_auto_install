"""Schema baseline matching the bundled SQLite database; apply migrate next."""

init_db = """
CREATE TABLE IF NOT EXISTS client(
        client_id INTEGER PRIMARY KEY AUTOINCREMENT,
        fullname VARCHAR(100),
        phone VARCHAR(11) UNIQUE,
        is_partner boolean,
        discount INTEGER DEFAULT 0
    );

CREATE TABLE IF NOT EXISTS car_brands(
        brand_id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_name VARCHAR(100)
        );

CREATE TABLE IF NOT EXISTS car_models(
        model_id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_id INTEGER,
        model_name VARCHAR(100),
        model_year INTEGER,
        FOREIGN KEY (brand_id)  REFERENCES car_brands(brand_id) ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS client_cars(
        client_car_id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        model_id INTEGER,
        FOREIGN KEY (client_id)  REFERENCES client(client_id) ON DELETE CASCADE,
        FOREIGN KEY (model_id)  REFERENCES car_models(model_id) ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS specialist(
        specialist_id INTEGER PRIMARY KEY AUTOINCREMENT,
        fullname VARCHAR(100),
        phone VARCHAR(11) UNIQUE
    );

CREATE TABLE IF NOT EXISTS box(
        box_id INTEGER PRIMARY KEY AUTOINCREMENT,
        specialist_id INTEGER,
        address VARCHAR(150),
        FOREIGN KEY (specialist_id)  REFERENCES specialist(specialist_id) ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS type_device(
        type_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name VARCHAR(100),
        price_mount DECIMAL(9,2)
    );

CREATE TABLE IF NOT EXISTS devices(
        device_id INTEGER PRIMARY KEY AUTOINCREMENT,
        type_id INTEGER,
        name VARCHAR(100),
        price DECIMAL(9,2),
        availble INTEGER,
        producer VARCHAR(30),
        FOREIGN KEY (type_id)  REFERENCES type_device(type_id) ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS status(
        status_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name VARCHAR(80)
    );

CREATE TABLE IF NOT EXISTS "work_schedule"
(
    schedule_id   INTEGER
        primary key autoincrement,
    box_id        INTEGER
        references box
            on delete cascade,
    schedule_date DATE,
    work_hour     TEXT,
    is_free       boolean default true
);

CREATE TABLE IF NOT EXISTS "mount"
(
    mount_id      INTEGER
        primary key autoincrement,
    client_car_id INTEGER
        references client_cars
            on delete cascade,
    schedule_id   INT
        references work_schedule
            on delete cascade,
    time_mount    TIME,
    date_mount    TIME,
    status_id     INTEGER
        references status
            on delete cascade
);

CREATE TABLE IF NOT EXISTS equipment(
        equipment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER,
        mount_id INTEGER,
        serial_number VARCHAR(60) UNIQUE,
        is_to_mount boolean, quantity integer not null,
        FOREIGN KEY (device_id)  REFERENCES devices(device_id) ON DELETE CASCADE,
        FOREIGN KEY (mount_id)  REFERENCES mount(mount_id) ON DELETE CASCADE
    );

CREATE TABLE IF NOT EXISTS history_mount(
        history_id INTEGER PRIMARY KEY AUTOINCREMENT,
        mount_id INTEGER,
        status_id INTEGER,
        time_update TIME,
        FOREIGN KEY (mount_id)  REFERENCES mount(mount_id) ON DELETE CASCADE
    );
"""
