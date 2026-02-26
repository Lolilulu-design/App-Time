from flask import Flask, jsonify, request, render_template, abort
from app.database import init_db
from app import repository as repo

app = Flask(__name__)


# ---------------------------------------------------------------------------
# Initialise DB on startup
# ---------------------------------------------------------------------------

init_db()


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    return render_template('index.html')


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

@app.route('/api/projects', methods=['GET'])
def list_projects():
    return jsonify(repo.get_all_projects())


@app.route('/api/projects', methods=['POST'])
def create_project():
    data = request.get_json()
    name = (data or {}).get('name', '').strip()
    if not name:
        abort(400, 'name is required')
    if len(name) > 50:
        abort(400, 'name must be 50 characters or fewer')
    try:
        project = repo.create_project(name)
        return jsonify(project), 201
    except Exception as e:
        abort(400, str(e))


@app.route('/api/projects/<int:project_id>', methods=['PUT'])
def update_project(project_id):
    data = request.get_json()
    name = (data or {}).get('name', '').strip()
    if not name:
        abort(400, 'name is required')
    if len(name) > 50:
        abort(400, 'name must be 50 characters or fewer')
    project = repo.update_project(project_id, name)
    if not project:
        abort(404)
    return jsonify(project)


@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
def delete_project(project_id):
    repo.delete_project(project_id)
    return '', 204


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

@app.route('/api/tasks', methods=['GET'])
def list_tasks():
    return jsonify(repo.get_all_tasks())


@app.route('/api/tasks', methods=['POST'])
def create_task():
    data = request.get_json()
    name = (data or {}).get('name', '').strip()
    project_id = (data or {}).get('project_id')
    if not name:
        abort(400, 'name is required')
    if len(name) > 50:
        abort(400, 'name must be 50 characters or fewer')
    task = repo.create_task(name, project_id)
    return jsonify(task), 201


@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    data = request.get_json()
    name = (data or {}).get('name', '').strip()
    project_id = data.get('project_id') if data else None
    if not name:
        abort(400, 'name is required')
    if len(name) > 50:
        abort(400, 'name must be 50 characters or fewer')
    task = repo.update_task(task_id, name, project_id)
    if not task:
        abort(404)
    return jsonify(task)


@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    repo.delete_task(task_id)
    return '', 204


# ---------------------------------------------------------------------------
# Timer
# ---------------------------------------------------------------------------

@app.route('/api/timer/state', methods=['GET'])
def timer_state():
    return jsonify(repo.get_timer_state())


@app.route('/api/timer/start', methods=['POST'])
def start_timer():
    data = request.get_json()
    task_id = (data or {}).get('task_id')
    if not task_id:
        abort(400, 'task_id is required')
    return jsonify(repo.start_timer(task_id))


@app.route('/api/timer/pause', methods=['POST'])
def pause_timer():
    return jsonify(repo.pause_timer())


@app.route('/api/timer/resume', methods=['POST'])
def resume_timer():
    return jsonify(repo.resume_timer())


@app.route('/api/timer/stop', methods=['POST'])
def stop_timer():
    return jsonify(repo.stop_timer())


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

@app.route('/api/report/today', methods=['GET'])
def today_report():
    return jsonify(repo.get_today_report())


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(400)
def bad_request(e):
    return jsonify({'error': str(e.description)}), 400


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    app.run(debug=True, port=5000)
