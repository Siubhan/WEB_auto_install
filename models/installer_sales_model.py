from models.client_index_model import record_status

# Actions are constrained by type and current status, not arbitrary supplied IDs.
INSTALL_ACTIONS={1: {'start':7,'cancel':8},7: {'complete':3}}
SALE_ACTIONS={2: {'prepare':4,'cancel':8},6: {'prepare':4,'cancel':8},
              7: {'prepare':4},4: {'issue':5,'cancel':8}}
LABELS={'start':'Принять в работу','complete':'Завершить установку',
        'prepare':'Готов к выдаче','issue':'Выдать','cancel':'Отменить'}


def get_orders(conn):
    sql="""SELECT m.mount_id,m.status_id,s.name,c.fullname,cb.brand_name || ' ' || cm.model_name,
              w.schedule_date,w.work_hour,b.address,
              GROUP_CONCAT(d.name || ' × ' || e.quantity, '; '),
              MAX(CASE WHEN e.is_to_mount=1 THEN 1 ELSE 0 END) AS is_install,m.duration_minutes
        FROM mount m JOIN status s ON s.status_id=m.status_id
        JOIN client_cars cc ON cc.client_car_id=m.client_car_id
        JOIN client c ON c.client_id=cc.client_id
        JOIN car_models cm ON cm.model_id=cc.model_id
        JOIN car_brands cb ON cb.brand_id=cm.brand_id
        JOIN equipment e ON e.mount_id=m.mount_id JOIN devices d ON d.device_id=e.device_id
        LEFT JOIN work_schedule w ON w.schedule_id=m.schedule_id
        LEFT JOIN box b ON b.box_id=w.box_id
        GROUP BY m.mount_id ORDER BY m.mount_id DESC"""
    columns=['id','status_id','status','client','car','date','time','box','items','is_install','duration']
    orders=[]
    for row in conn.execute(sql):
        item=dict(zip(columns,row))
        actions=(INSTALL_ACTIONS if item['is_install'] else SALE_ACTIONS).get(item['status_id'],{})
        item['actions']=[(action,LABELS[action]) for action in actions]
        orders.append(item)
    return orders


def perform_action(conn,mount_id,action):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("""SELECT m.status_id,m.stock_reserved,
            EXISTS(SELECT 1 FROM equipment WHERE mount_id=m.mount_id AND is_to_mount=1)
            FROM mount m WHERE m.mount_id=?""",(mount_id,)).fetchone()
        if row is None:
            raise ValueError("Заказ не найден.")
        old,reserved,is_install=row
        target=(INSTALL_ACTIONS if is_install else SALE_ACTIONS).get(old,{}).get(action)
        if target is None:
            raise ValueError("Действие недоступно для текущего статуса заказа.")
        if target==8:
            if reserved:
                conn.execute("""UPDATE devices SET availble=availble+
                    (SELECT SUM(quantity) FROM equipment WHERE mount_id=? AND device_id=devices.device_id)
                    WHERE device_id IN (SELECT device_id FROM equipment WHERE mount_id=?)""",(mount_id,mount_id))
            ids=[r[0] for r in conn.execute("SELECT schedule_id FROM mount_slots WHERE mount_id=? AND active=1",(mount_id,))]
            conn.execute("UPDATE mount_slots SET active=0 WHERE mount_id=?",(mount_id,))
            if ids:
                conn.executemany("UPDATE work_schedule SET is_free=1 WHERE schedule_id=?",[(i,) for i in ids])
        if target in (3,5,8):
            conn.execute("UPDATE mount SET status_id=?,stock_reserved=0 WHERE mount_id=?",(target,mount_id))
        else:
            conn.execute("UPDATE mount SET status_id=? WHERE mount_id=?",(target,mount_id))
        record_status(conn,mount_id,target)
    return target
