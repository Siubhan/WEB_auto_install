import hmac
from contextlib import closing
from app import app
from flask import render_template, request, session, abort, redirect, url_for, flash
from utils import get_db_connection
from models.installer_sales_model import get_orders, perform_action


@app.route('/installer_sales', methods=['GET'])
def sell_items():
    with closing(get_db_connection()) as conn:
        orders=get_orders(conn)
    return render_template("installer_sale.html",
        installs=[o for o in orders if o['is_install']],
        sales=[o for o in orders if not o['is_install']])


@app.route('/installer/orders/<int:mount_id>/action', methods=['POST'])
def installer_order_action(mount_id):
    expected=session.get('_csrf')
    provided=request.form.get('csrf_token','')
    if not expected or not hmac.compare_digest(expected,provided):
        abort(403)
    with closing(get_db_connection()) as conn:
        try:
            perform_action(conn,mount_id,request.form.get('action',''))
        except ValueError as exc:
            flash(str(exc),'error')
            return redirect(url_for('sell_items'))
    flash('Статус заказа обновлён.','success')
    return redirect(url_for('sell_items'))
