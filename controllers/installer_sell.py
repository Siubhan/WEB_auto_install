from contextlib import closing
from app import app
from flask import render_template
from utils import get_db_connection
from models.installer_sales_model import get_all_sales


@app.route('/installer_sales', methods=['GET'])
def sell_items():
    with closing(get_db_connection()) as conn:
        sales = get_all_sales(conn)
        return render_template("installer_sale.html", sales=sales,
            table_title=['№ заказа','Машина','Адрес','Дата установки','Время','Статус'])
