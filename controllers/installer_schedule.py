from contextlib import closing
from app import app
from flask import render_template, request
from utils import get_db_connection
from models.client_schedule_model import get_boxes, get_schedule_box, ensure_schedule


@app.route('/installer_schedule', methods=['GET'])
def show_schedule():
    with closing(get_db_connection()) as conn:
        boxes = get_boxes(conn)
        box_id = request.args.get('box_id', default=1, type=int)
        ensure_schedule(conn)
        schedule = get_schedule_box(conn, box_id)
        dates = schedule[['schedule_date']].drop_duplicates()
        return render_template('installer_schedule.html', boxes=boxes,
                               box_id=box_id, schedule=schedule, dates=dates)
