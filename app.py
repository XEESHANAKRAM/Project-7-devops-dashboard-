from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import sqlite3
import json
import datetime
from prometheus_client import Counter, Histogram, Gauge, generate_latest
from jenkins_agent import JenkinsAgent
import threading
import time

app = Flask(__name__)
CORS(app)

# Prometheus metrics
deployment_counter = Counter('deployments_total', 'Total deployments', ['status'])
response_time = Histogram('http_request_duration_seconds', 'HTTP request latency')
active_services = Gauge('active_services_count', 'Number of active services')
build_success_rate = Gauge('build_success_rate', 'Jenkins build success rate')

# Initialize database
def init_db():
    conn = sqlite3.connect('data/dashboard.db')
    cursor = conn.cursor()
    
    # Create deployments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS deployments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_name TEXT NOT NULL,
            version TEXT NOT NULL,
            status TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            environment TEXT NOT NULL,
            build_number INTEGER
        )
    ''')
    
    # Create metrics table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            metric_name TEXT NOT NULL,
            metric_value REAL NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            tags TEXT
        )
    ''')
    
    # Create infrastructure table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS infrastructure (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            server_name TEXT NOT NULL,
            cpu_usage REAL NOT NULL,
            memory_usage REAL NOT NULL,
            disk_usage REAL NOT NULL,
            status TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

@app.route('/')
def dashboard():
    return render_template('index.html')

@app.route('/api/deployments')
def get_deployments():
    conn = sqlite3.connect('data/dashboard.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT service_name, version, status, timestamp, environment, build_number
        FROM deployments 
        ORDER BY timestamp DESC 
        LIMIT 50
    ''')
    
    deployments = []
    for row in cursor.fetchall():
        deployments.append({
            'service_name': row[0],
            'version': row[1],
            'status': row[2],
            'timestamp': row[3],
            'environment': row[4],
            'build_number': row[5]
        })
    
    conn.close()
    return jsonify(deployments)

@app.route('/api/deployments', methods=['POST'])
def add_deployment():
    data = request.json
    
    conn = sqlite3.connect('data/dashboard.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO deployments (service_name, version, status, environment, build_number)
        VALUES (?, ?, ?, ?, ?)
    ''', (data['service_name'], data['version'], data['status'], 
          data['environment'], data.get('build_number')))
    
    conn.commit()
    conn.close()
    
    # Update Prometheus metrics
    deployment_counter.labels(status=data['status']).inc()
    
    return jsonify({'status': 'success'})

@app.route('/api/metrics')
def get_metrics():
    conn = sqlite3.connect('data/dashboard.db')
    cursor = conn.cursor()
    
    # Get recent metrics
    cursor.execute('''
        SELECT metric_name, AVG(metric_value) as avg_value, COUNT(*) as count
        FROM metrics 
        WHERE timestamp > datetime('now', '-1 hour')
        GROUP BY metric_name
    ''')
    
    metrics = {}
    for row in cursor.fetchall():
        metrics[row[0]] = {
            'average': round(row[1], 2),
            'count': row[2]
        }
    
    conn.close()
    return jsonify(metrics)

@app.route('/api/infrastructure')
def get_infrastructure():
    conn = sqlite3.connect('data/dashboard.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT server_name, cpu_usage, memory_usage, disk_usage, status, timestamp
        FROM infrastructure 
        WHERE timestamp > datetime('now', '-5 minutes')
        ORDER BY timestamp DESC
    ''')
    
    servers = []
    for row in cursor.fetchall():
        servers.append({
            'server_name': row[0],
            'cpu_usage': row[1],
            'memory_usage': row[2],
            'disk_usage': row[3],
            'status': row[4],
            'timestamp': row[5]
        })
    
    conn.close()
    return jsonify(servers)

@app.route('/metrics')
def prometheus_metrics():
    return generate_latest()

@app.route('/api/jenkins/builds')
def get_jenkins_builds():
    jenkins_agent = JenkinsAgent()
    builds = jenkins_agent.get_recent_builds()
    return jsonify(builds)

# Background task to collect infrastructure metrics
def collect_infrastructure_metrics():
    import psutil
    import time
    
    while True:
        try:
            conn = sqlite3.connect('data/dashboard.db')
            cursor = conn.cursor()
            
            # Simulate multiple servers (in real scenario, collect from actual servers)
            servers = ['web-server-1', 'db-server-1', 'api-server-1']
            
            for server in servers:
                cpu_usage = psutil.cpu_percent(interval=1)
                memory = psutil.virtual_memory()
                disk = psutil.disk_usage('/')
                
                cursor.execute('''
                    INSERT INTO infrastructure (server_name, cpu_usage, memory_usage, disk_usage, status)
                    VALUES (?, ?, ?, ?, ?)
                ''', (server, cpu_usage, memory.percent, disk.percent, 'healthy'))
                
                # Update Prometheus gauge
                active_services.set(len(servers))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            print(f"Error collecting metrics: {e}")
        
        time.sleep(30)  # Collect every 30 seconds

if __name__ == '__main__':
    init_db()
    
    # Start background metrics collection
    metrics_thread = threading.Thread(target=collect_infrastructure_metrics, daemon=True)
    metrics_thread.start()
    
    app.run(debug=True, host='0.0.0.0', port=5000)