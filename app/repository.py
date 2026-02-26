from .database import get_connection
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_str():
    """Return current UTC time as ISO-8601 string (minute precision)."""
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:00')


def _row_to_dict(row):
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

def get_all_projects():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_project(name):
    conn = get_connection()
    with conn:
        cur = conn.execute("INSERT INTO projects (name) VALUES (?)", (name.strip(),))
        project_id = cur.lastrowid
    conn.close()
    return get_project(project_id)


def get_project(project_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    conn.close()
    return _row_to_dict(row)


def update_project(project_id, name):
    conn = get_connection()
    with conn:
        conn.execute("UPDATE projects SET name = ? WHERE id = ?", (name.strip(), project_id))
    conn.close()
    return get_project(project_id)


def delete_project(project_id):
    conn = get_connection()
    with conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.close()


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def get_all_tasks():
    conn = get_connection()
    rows = conn.execute("""
        SELECT t.id, t.name, t.project_id, t.created_at,
               p.name AS project_name
        FROM tasks t
        LEFT JOIN projects p ON t.project_id = p.id
        ORDER BY p.name NULLS LAST, t.name
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_task(name, project_id=None):
    conn = get_connection()
    with conn:
        cur = conn.execute(
            "INSERT INTO tasks (name, project_id) VALUES (?, ?)",
            (name.strip(), project_id)
        )
        task_id = cur.lastrowid
    conn.close()
    return get_task(task_id)


def get_task(task_id):
    conn = get_connection()
    row = conn.execute("""
        SELECT t.id, t.name, t.project_id, t.created_at,
               p.name AS project_name
        FROM tasks t
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (task_id,)).fetchone()
    conn.close()
    return _row_to_dict(row)


def update_task(task_id, name, project_id):
    conn = get_connection()
    with conn:
        conn.execute(
            "UPDATE tasks SET name = ?, project_id = ? WHERE id = ?",
            (name.strip(), project_id, task_id)
        )
    conn.close()
    return get_task(task_id)


def delete_task(task_id):
    conn = get_connection()
    with conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.close()


# ---------------------------------------------------------------------------
# App state
# ---------------------------------------------------------------------------

def get_app_state():
    conn = get_connection()
    row = conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone()
    conn.close()
    return _row_to_dict(row)


def _set_app_state(conn, active_entry_id, paused_at):
    conn.execute(
        "UPDATE app_state SET active_entry_id = ?, paused_at = ? WHERE id = 1",
        (active_entry_id, paused_at)
    )


# ---------------------------------------------------------------------------
# Timer
# ---------------------------------------------------------------------------

def _get_entry(conn, entry_id):
    return conn.execute(
        "SELECT * FROM time_entries WHERE id = ?", (entry_id,)
    ).fetchone()


def start_timer(task_id):
    """Stop any running timer and start a new one for task_id."""
    now = _now_str()
    conn = get_connection()
    with conn:
        state = _row_to_dict(conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone())
        # Stop current entry if one is running
        if state['active_entry_id']:
            _stop_entry(conn, state['active_entry_id'], state['paused_at'], now)

        # Create new entry
        cur = conn.execute(
            "INSERT INTO time_entries (task_id, started_at) VALUES (?, ?)",
            (task_id, now)
        )
        new_entry_id = cur.lastrowid
        _set_app_state(conn, new_entry_id, None)
    conn.close()
    return get_timer_state()


def pause_timer():
    """Pause the running timer."""
    now = _now_str()
    conn = get_connection()
    with conn:
        state = _row_to_dict(conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone())
        if not state['active_entry_id'] or state['paused_at']:
            conn.close()
            return get_timer_state()
        _set_app_state(conn, state['active_entry_id'], now)
    conn.close()
    return get_timer_state()


def resume_timer():
    """Resume a paused timer, accumulating the paused duration."""
    now = _now_str()
    conn = get_connection()
    with conn:
        state = _row_to_dict(conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone())
        if not state['active_entry_id'] or not state['paused_at']:
            conn.close()
            return get_timer_state()

        # Calculate how long it was paused
        paused_at_dt = datetime.fromisoformat(state['paused_at'].replace('Z', '+00:00')) \
            if '+' in state['paused_at'] or 'Z' in state['paused_at'] \
            else datetime.fromisoformat(state['paused_at'])
        now_dt = datetime.fromisoformat(now)
        pause_secs = int((now_dt - paused_at_dt).total_seconds())

        conn.execute("""
            UPDATE time_entries
            SET paused_duration_seconds = paused_duration_seconds + ?
            WHERE id = ?
        """, (pause_secs, state['active_entry_id']))
        _set_app_state(conn, state['active_entry_id'], None)
    conn.close()
    return get_timer_state()


def _stop_entry(conn, entry_id, paused_at, now):
    """Internal: stop an entry, accumulating any in-progress pause."""
    extra_pause = 0
    if paused_at:
        paused_at_dt = datetime.fromisoformat(paused_at)
        now_dt = datetime.fromisoformat(now)
        extra_pause = int((now_dt - paused_at_dt).total_seconds())

    conn.execute("""
        UPDATE time_entries
        SET stopped_at = ?,
            paused_duration_seconds = paused_duration_seconds + ?
        WHERE id = ?
    """, (now, extra_pause, entry_id))


def stop_timer():
    """End the current timer."""
    now = _now_str()
    conn = get_connection()
    with conn:
        state = _row_to_dict(conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone())
        if not state['active_entry_id']:
            conn.close()
            return get_timer_state()
        _stop_entry(conn, state['active_entry_id'], state['paused_at'], now)
        _set_app_state(conn, None, None)
    conn.close()
    return get_timer_state()


def get_timer_state():
    """Return full current timer state including task details."""
    conn = get_connection()
    state = _row_to_dict(conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone())

    if not state['active_entry_id']:
        conn.close()
        return {'status': 'idle', 'entry': None, 'task': None}

    entry = _row_to_dict(_get_entry(conn, state['active_entry_id']))
    task = _row_to_dict(conn.execute("""
        SELECT t.id, t.name, t.project_id, p.name AS project_name
        FROM tasks t LEFT JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (entry['task_id'],)).fetchone())
    conn.close()

    status = 'paused' if state['paused_at'] else 'running'
    return {
        'status': status,
        'entry': entry,
        'task': task,
        'paused_at': state['paused_at']
    }


# ---------------------------------------------------------------------------
# Reports — today's totals
# ---------------------------------------------------------------------------

def get_today_report():
    conn = get_connection()

    # Per task
    per_task = conn.execute("""
        SELECT
            t.id AS task_id,
            t.name AS task,
            COALESCE(p.name, '') AS project,
            t.project_id,
            SUM(
                (JULIANDAY(COALESCE(e.stopped_at, datetime('now')))
                 - JULIANDAY(e.started_at)) * 86400
                - e.paused_duration_seconds
            ) AS total_seconds
        FROM time_entries e
        JOIN tasks t ON e.task_id = t.id
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE DATE(e.started_at) = DATE('now')
        GROUP BY t.id, t.name, p.name
        ORDER BY total_seconds DESC
    """).fetchall()

    # Per project
    per_project = conn.execute("""
        SELECT
            COALESCE(p.name, 'No project') AS project,
            SUM(
                (JULIANDAY(COALESCE(e.stopped_at, datetime('now')))
                 - JULIANDAY(e.started_at)) * 86400
                - e.paused_duration_seconds
            ) AS total_seconds
        FROM time_entries e
        JOIN tasks t ON e.task_id = t.id
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE DATE(e.started_at) = DATE('now')
        GROUP BY p.id, p.name
        ORDER BY total_seconds DESC
    """).fetchall()

    conn.close()

    def fmt(seconds):
        seconds = max(0, int(seconds))
        h = seconds // 3600
        m = (seconds % 3600) // 60
        return f"{h}h {m:02d}m"

    return {
        'per_task': [
            {**dict(r), 'total_time': fmt(r['total_seconds'])}
            for r in per_task
        ],
        'per_project': [
            {**dict(r), 'total_time': fmt(r['total_seconds'])}
            for r in per_project
        ]
    }
