from flask import Flask, jsonify, request
from flask_cors import CORS
import math
import sqlite3
from datetime import datetime

app = Flask(__name__)
CORS(app)

DATABASE = "queuemind.db"


# DATABASE CONNECTION
def get_db():
    return sqlite3.connect(DATABASE)


# CREATE DATABASE TABLE
def create_table():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS visitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE,
            name TEXT,
            service TEXT,
            status TEXT,
            registered_at TEXT,
            started_at TEXT,
            completed_at TEXT,
            priority TEXT DEFAULT 'Normal'
        )
    """)

    columns = [
        row[1] for row in conn.execute(
            "PRAGMA table_info(visitors)"
        ).fetchall()
    ]

    for column in [
    "registered_at",
    "started_at",
    "completed_at",
    "priority",
    "counter"
]:
        if column not in columns:
            if column == "priority":
             conn.execute(
        "ALTER TABLE visitors ADD COLUMN priority TEXT" \
        " DEFAULT 'Normal'"
    )
            elif column == "counter":
             conn.execute(
        "ALTER TABLE visitors ADD COLUMN counter INTEGER"
    )

    conn.commit()
    conn.close()
    return jsonify({
    "message": "Registration successful!",
    "token": token,
    "name": name,
    "service": service,
    "status": "Waiting",
    "priority": priority,
    "visitor": {
        "token": token,
        "name": name,
        "service": service,
        "status": "Waiting",
        "priority": priority
    }
}), 201


create_table()


# GET ALL VISITORS
def get_all_visitors():
    conn = get_db()
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT * FROM visitors ORDER BY id"
    ).fetchall()

    conn.close()

    return [dict(row) for row in rows]


# WAITING TIME CALCULATION
def calculate_waiting_time():
    conn = get_db()
    conn.row_factory = sqlite3.Row

    waiting_count = conn.execute(
        "SELECT COUNT(*) FROM visitors WHERE status='Waiting'"
    ).fetchone()[0]

    serving_count = conn.execute(
        "SELECT COUNT(*) FROM visitors WHERE status='Serving'"
    ).fetchone()[0]

    completed = conn.execute("""
        SELECT started_at, completed_at
        FROM visitors
        WHERE status='Completed'
        AND started_at IS NOT NULL
        AND completed_at IS NOT NULL
    """).fetchall()

    conn.close()

    service_times = []

    for visitor in completed:
        try:
            start = datetime.fromisoformat(visitor["started_at"])
            end = datetime.fromisoformat(visitor["completed_at"])

            minutes = (end - start).total_seconds() / 60

            if 0 < minutes <= 60:
                service_times.append(minutes)

        except (ValueError, TypeError):
            continue

    if service_times:
        average_service_time = sum(service_times) / len(service_times)
        prediction_method = "Historical average service time"
    else:
        average_service_time = 4
        prediction_method = "Initial estimate (4 minutes per visitor)"

    predicted_wait = math.ceil(
        waiting_count * average_service_time
    )

    if serving_count > 0:
        predicted_wait += math.ceil(average_service_time)

    return {
        "waiting_visitors": waiting_count,
        "serving_visitors": serving_count,
        "average_service_time": round(average_service_time, 2),
        "predicted_wait": predicted_wait,
        "unit": "minutes",
        "prediction_method": prediction_method
    }


# HOME PAGE
@app.route("/")
def home():
    return jsonify({
        "message": "QueueMind AI Backend is Running!",
        "status": "Success"
    })


# QUEUE SUMMARY
@app.route("/api/queue")
def queue():
    prediction = calculate_waiting_time()

    return jsonify({
        "waiting": prediction["waiting_visitors"],
        "waiting_visitors": prediction["waiting_visitors"],
        "active_counters": 3,
        "average_wait": prediction["average_service_time"],
        "predicted_wait": prediction["predicted_wait"],
        "unit": "minutes"
    })


# REGISTER VISITOR WITH PRIORITY
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json() or {}

    name = data.get("name", "").strip()
    service = data.get("service", "").strip()
    priority = data.get("priority", "Normal").strip()

    allowed_priorities = ["Emergency", "High", "Normal"]

    if not name or not service:
        return jsonify({
            "message": "Please enter all details"
        }), 400

    if priority not in allowed_priorities:
        return jsonify({
            "message": "Invalid priority level"
        }), 400

    conn = get_db()

    next_id = conn.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM visitors"
    ).fetchone()[0]

    token = f"QM{next_id:03d}"

    conn.execute("""
        INSERT INTO visitors
        (token, name, service, status, registered_at, priority)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        token,
        name,
        service,
        "Waiting",
        datetime.now().isoformat(),
        priority
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Registration successful!",
        "visitor": {
            "token": token,
            "name": name,
            "service": service,
            "status": "Waiting",
            "priority": priority
        }
    }), 201


# VISITOR LIST
@app.route("/api/visitors")
def visitors_list():
    visitors = get_all_visitors()

    return jsonify({
        "visitors": visitors,
        "total": len(visitors)
    })


# CALL NEXT VISITOR USING PRIORITY
@app.route("/api/call-next", methods=["POST"])
def call_next():
    conn = get_db()
    conn.row_factory = sqlite3.Row

    visitor = conn.execute("""
        SELECT * FROM visitors
        WHERE status = 'Waiting'
        ORDER BY
            CASE priority
                WHEN 'Emergency' THEN 1
                WHEN 'High' THEN 2
                ELSE 3
            END,
            id ASC
        LIMIT 1
    """).fetchone()

    if visitor is None:
        conn.close()

        return jsonify({
            "message": "No waiting visitors available"
        }), 404

    now = datetime.now().isoformat()

    conn.execute("""
        UPDATE visitors
        SET status = 'Serving', started_at = ?
        WHERE id = ?
    """, (now, visitor["id"]))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Now serving " + visitor["token"],
        "visitor": {
            "token": visitor["token"],
            "name": visitor["name"],
            "service": visitor["service"],
            "status": "Serving",
            "priority": visitor["priority"]
        }
    })


# COMPLETE VISITOR
@app.route("/api/complete", methods=["POST"])
def complete_visitor():
    conn = get_db()
    conn.row_factory = sqlite3.Row

    visitor = conn.execute("""
        SELECT * FROM visitors
        WHERE status = 'Serving'
        ORDER BY started_at ASC, id ASC
        LIMIT 1
    """).fetchone()

    if visitor is None:
        conn.close()

        return jsonify({
            "message": "No visitor is currently being served"
        }), 404

    now = datetime.now().isoformat()

    conn.execute("""
        UPDATE visitors
        SET status = 'Completed', completed_at = ?
        WHERE id = ?
    """, (now, visitor["id"]))

    conn.commit()
    conn.close()

    return jsonify({
        "message": visitor["token"] + " completed successfully"
    })


# WAITING TIME PREDICTION
@app.route("/api/predict-wait")
def predict_wait():
    prediction = calculate_waiting_time()

    return jsonify({
        **prediction,
        "message": (
            f"Estimated waiting time: "
            f"{prediction['predicted_wait']} minutes"
        )
    })


# AI CROWD PREDICTION
@app.route("/api/crowd-prediction")
def crowd_prediction():

    conn = get_db()

    waiting = conn.execute("""
        SELECT COUNT(*) FROM visitors
        WHERE status = 'Waiting'
    """).fetchone()[0]

    serving = conn.execute("""
        SELECT COUNT(*) FROM visitors
        WHERE status = 'Serving'
    """).fetchone()[0]

    conn.close()

    total_active = waiting + serving

    if total_active <= 5:
        crowd_level = "Low"
        recommendation = "Queue is under control."

    elif total_active <= 15:
        crowd_level = "Medium"
        recommendation = "Moderate crowd. Monitor the queue."

    else:
        crowd_level = "High"
        recommendation = "High crowd. Consider opening another counter."

    return jsonify({
        "active_visitors": total_active,
        "waiting_visitors": waiting,
        "serving_visitors": serving,
        "crowd_level": crowd_level,
        "recommendation": recommendation,
        "prediction_method": "Live queue analysis"
    })
# AUTOMATIC COUNTER ALLOCATION
@app.route("/api/counters")
def get_counters():

    conn = get_db()
    conn.row_factory = sqlite3.Row

    counters = []

    for counter_number in range(1, 4):

        visitor = conn.execute("""
            SELECT token, name, priority
            FROM visitors
            WHERE status = 'Serving'
            AND counter = ?
            LIMIT 1
        """, (counter_number,)).fetchone()

        if visitor:
            counters.append({
                "counter": counter_number,
                "status": "Occupied",
                "token": visitor["token"],
                "visitor": visitor["name"],
                "priority": visitor["priority"]
            })
        else:
            counters.append({
                "counter": counter_number,
                "status": "Available",
                "token": None,
                "visitor": None,
                "priority": None
            })

    conn.close()

    return jsonify({"counters": counters})


@app.route("/api/allocate-counter", methods=["POST"])
def allocate_counter():

    conn = get_db()
    conn.row_factory = sqlite3.Row

    columns = [
        row[1] for row in conn.execute(
            "PRAGMA table_info(visitors)"
        ).fetchall()
    ]

    if "counter" not in columns:
        conn.execute(
            "ALTER TABLE visitors ADD COLUMN counter INTEGER"
        )
        conn.commit()

    visitor = conn.execute("""
        SELECT * FROM visitors
        WHERE status = 'Waiting'
        ORDER BY
            CASE priority
                WHEN 'Emergency' THEN 1
                WHEN 'High' THEN 2
                ELSE 3
            END,
            id ASC
        LIMIT 1
    """).fetchone()

    if visitor is None:
        conn.close()
        return jsonify({"message": "No waiting visitors"}), 404

    occupied = conn.execute("""
        SELECT counter FROM visitors
        WHERE status = 'Serving'
        AND counter IS NOT NULL
    """).fetchall()

    occupied_numbers = [row["counter"] for row in occupied]

    available = next(
        (number for number in range(1, 4)
         if number not in occupied_numbers),
        None
    )

    if available is None:
        conn.close()
        return jsonify({"message": "All counters are busy"}), 409

    now = datetime.now().isoformat()

    conn.execute("""
        UPDATE visitors
        SET status = 'Serving',
            started_at = ?,
            counter = ?
        WHERE id = ?
    """, (now, available, visitor["id"]))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Visitor allocated successfully",
        "counter": available,
        "token": visitor["token"],
        "visitor": visitor["name"],
        "priority": visitor["priority"]
    })
# DAILY QUEUE ANALYTICS
@app.route("/api/daily-analytics")
def daily_analytics():

    conn = get_db()
    conn.row_factory = sqlite3.Row

    today = datetime.now().date().isoformat()

    total = conn.execute("""
        SELECT COUNT(*) FROM visitors
        WHERE DATE(registered_at) = ?
    """, (today,)).fetchone()[0]

    completed = conn.execute("""
        SELECT COUNT(*) FROM visitors
        WHERE DATE(completed_at) = ?
    """, (today,)).fetchone()[0]

    services = conn.execute("""
        SELECT service, COUNT(*) AS count
        FROM visitors
        WHERE DATE(registered_at) = ?
        GROUP BY service
        ORDER BY count DESC
    """, (today,)).fetchall()

    most_requested = services[0]["service"] if services else "No data"

    conn.close()

    return jsonify({
        "total_today": total,
        "completed_today": completed,
        "most_requested_service": most_requested,
        "service_breakdown": [
            {"service": row["service"], "count": row["count"]}
            for row in services
        ]
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
