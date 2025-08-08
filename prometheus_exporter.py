from prometheus_client import start_http_server, Counter, Histogram, Gauge, Info
import sqlite3
import time
import threading
import requests
import json

class PrometheusExporter:
    def __init__(self, port=8000):
        self.port = port
        
        # Define custom metrics
        self.deployment_total = Counter(
            'devops_deployments_total', 
            'Total number of deployments',
            ['service', 'environment', 'status']
        )
        
        self.infrastructure_cpu = Gauge(
            'devops_infrastructure_cpu_usage_percent',
            'CPU usage percentage',
            ['server']
        )
        
        self.infrastructure_memory = Gauge(
            'devops_infrastructure_memory_usage_percent',
            'Memory usage percentage',
            ['server']
        )
        
        self.infrastructure_disk = Gauge(
            'devops_infrastructure_disk_usage_percent',
            'Disk usage percentage',
            ['server']
        )
        
        self.build_duration = Histogram(
            'devops_build_duration_seconds',
            'Build duration in seconds',
            ['job_name', 'status']
        )
        
        self.service_uptime = Gauge(
            'devops_service_uptime_seconds',
            'Service uptime in seconds',
            ['service']
        )
        
        self.active_deployments = Gauge(
            'devops_active_deployments',
            'Number of active deployments'
        )
        
        # Application info
        self.app_info = Info(
            'devops_dashboard_info',
            'DevOps Dashboard application information'
        )
        self.app_info.info({
            'version': '1.0.0',
            'author': 'DevOps Team',
            'environment': 'development'
        })

    def start_server(self):
        """Start the Prometheus metrics HTTP server"""
        start_http_server(self.port)
        print(f"Prometheus metrics server started on port {self.port}")
        
        # Start metrics collection in background
        collector_thread = threading.Thread(target=self.collect_metrics, daemon=True)
        collector_thread.start()
    
    def collect_metrics(self):
        """Continuously collect metrics from database"""
        while True:
            try:
                self._collect_deployment_metrics()
                self._collect_infrastructure_metrics()
                self._collect_build_metrics()
                time.sleep(15)  # Collect every 15 seconds
                
            except Exception as e:
                print(f"Error collecting metrics: {e}")
                time.sleep(30)
    
    def _collect_deployment_metrics(self):
        """Collect deployment-related metrics"""
        try:
            conn = sqlite3.connect('data/dashboard.db')
            cursor = conn.cursor()
            
            # Count deployments by status
            cursor.execute('''
                SELECT service_name, environment, status, COUNT(*)
                FROM deployments
                WHERE timestamp > datetime('now', '-24 hours')
                GROUP BY service_name, environment, status
            ''')
            
            for row in cursor.fetchall():
                service, environment, status, count = row
                self.deployment_total.labels(
                    service=service,
                    environment=environment,
                    status=status
                ).inc(count)
            
            # Count active deployments
            cursor.execute('''
                SELECT COUNT(DISTINCT service_name)
                FROM deployments
                WHERE status = 'success' AND timestamp > datetime('now', '-1 hour')
            ''')
            
            active_count = cursor.fetchone()[0]
            self.active_deployments.set(active_count)
            
            conn.close()
            
        except Exception as e:
            print(f"Error collecting deployment metrics: {e}")
    
    def _collect_infrastructure_metrics(self):
        """Collect infrastructure metrics"""
        try:
            conn = sqlite3.connect('data/dashboard.db')
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT server_name, cpu_usage, memory_usage, disk_usage
                FROM infrastructure
                WHERE timestamp > datetime('now', '-5 minutes')
                ORDER BY timestamp DESC
                LIMIT 10
            ''')
            
            for row in cursor.fetchall():
                server, cpu, memory, disk = row
                
                self.infrastructure_cpu.labels(server=server).set(cpu)
                self.infrastructure_memory.labels(server=server).set(memory)
                self.infrastructure_disk.labels(server=server).set(disk)
            
            conn.close()
            
        except Exception as e:
            print(f"Error collecting infrastructure metrics: {e}")
    
    def _collect_build_metrics(self):
        """Collect build metrics from Jenkins"""
        try:
            # This would typically connect to Jenkins API
            # For demo purposes, we'll simulate build data
            builds = [
                {'job': 'frontend-app', 'duration': 120, 'status': 'success'},
                {'job': 'backend-api', 'duration': 180, 'status': 'success'},
                {'job': 'database-migration', 'duration': 45, 'status': 'failed'},
            ]
            
            for build in builds:
                self.build_duration.labels(
                    job_name=build['job'],
                    status=build['status']
                ).observe(build['duration'])
                
        except Exception as e:
            print(f"Error collecting build metrics: {e}")

    def record_deployment(self, service, environment, status):
        """Record a new deployment event"""
        self.deployment_total.labels(
            service=service,
            environment=environment,
            status=status
        ).inc()

    def update_service_uptime(self, service, uptime_seconds):
        """Update service uptime metric"""
        self.service_uptime.labels(service=service).set(uptime_seconds)

# Custom metric collection functions
def collect_custom_metrics():
    """Collect additional custom metrics"""
    exporter = PrometheusExporter()
    
    # Example: Monitor external services
    services_to_monitor = [
        'https://api.example.com/health',
        'https://frontend.example.com/health',
        'https://database.example.com/health'
    ]
    
    for service_url in services_to_monitor:
        try:
            response = requests.get(service_url, timeout=5)
            uptime = 1 if response.status_code == 200 else 0
            service_name = service_url.split('//')[1].split('.')[0]
            
            # Record uptime metric
            exporter.service_uptime.labels(service=service_name).set(uptime)
            
        except Exception:
            # Service is down
            service_name = service_url.split('//')[1].split('.')[0]
            exporter.service_uptime.labels(service=service_name).set(0)

if __name__ == '__main__':
    # Initialize and start the Prometheus exporter
    exporter = PrometheusExporter(port=8000)
    exporter.start_server()
    
    print("Prometheus exporter running...")
    print("Metrics available at: http://localhost:8000/metrics")
    
    # Keep the script running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Shutting down Prometheus exporter...")