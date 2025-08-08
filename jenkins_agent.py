import jenkins
import json
import sqlite3
import requests
from datetime import datetime, timedelta
import os
from typing import List, Dict, Optional

class JenkinsAgent:
    def __init__(self, config_file='config/jenkins_config.json'):
        """Initialize Jenkins agent with configuration"""
        self.config = self._load_config(config_file)
        self.server = None
        self._connect_to_jenkins()
    
    def _load_config(self, config_file: str) -> Dict:
        """Load Jenkins configuration from file"""
        default_config = {
            'url': 'http://localhost:8080',
            'username': 'admin',
            'password': 'admin',
            'jobs_to_monitor': [
                'frontend-build',
                'backend-api',
                'database-migration',
                'deployment-pipeline'
            ]
        }
        
        try:
            with open(config_file, 'r') as f:
                config = json.load(f)
                return {**default_config, **config}
        except FileNotFoundError:
            print(f"Config file {config_file} not found. Using defaults.")
            return default_config
    
    def _connect_to_jenkins(self):
        """Establish connection to Jenkins server"""
        try:
            self.server = jenkins.Jenkins(
                self.config['url'],
                username=self.config['username'],
                password=self.config['password']
            )
            
            # Test connection
            user = self.server.get_whoami()
            print(f"Connected to Jenkins as: {user['fullName']}")
            
        except Exception as e:
            print(f"Failed to connect to Jenkins: {e}")
            self.server = None
    
    def get_recent_builds(self, hours: int = 24) -> List[Dict]:
        """Get recent builds from monitored jobs"""
        if not self.server:
            return self._get_mock_builds()  # Return mock data if Jenkins unavailable
        
        builds = []
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        for job_name in self.config['jobs_to_monitor']:
            try:
                job_info = self.server.get_job_info(job_name)
                
                for build in job_info['builds'][:10]:  # Last 10 builds
                    build_info = self.server.get_build_info(job_name, build['number'])
                    build_time = datetime.fromtimestamp(build_info['timestamp'] / 1000)
                    
                    if build_time > cutoff_time:
                        builds.append({
                            'job_name': job_name,
                            'build_number': build_info['number'],
                            'status': build_info['result'],
                            'timestamp': build_time.isoformat(),
                            'duration': build_info['duration'] / 1000,  # Convert to seconds
                            'url': build_info['url'],
                            'description': build_info.get('description', ''),
                            'changes': self._extract_changes(build_info)
                        })
                        
            except jenkins.JenkinsException as e:
                print(f"Error getting builds for job {job_name}: {e}")
                continue
        
        # Sort by timestamp, newest first
        builds.sort(key=lambda x: x['timestamp'], reverse=True)
        return builds
    
    def _extract_changes(self, build_info: Dict) -> List[Dict]:
        """Extract change information from build"""
        changes = []
        
        for changeset in build_info.get('changeSets', []):
            for item in changeset.get('items', []):
                changes.append({
                    'author': item.get('author', {}).get('fullName', 'Unknown'),
                    'message': item.get('msg', ''),
                    'timestamp': item.get('timestamp', ''),
                    'files': [f.get('file') for f in item.get('paths', [])]
                })
        
        return changes
    
    def get_build_statistics(self) -> Dict:
        """Get build statistics and success rates"""
        builds = self.get_recent_builds(hours=168)  # Last week
        
        stats = {
            'total_builds': len(builds),
            'successful_builds': 0,
            'failed_builds': 0,
            'unstable_builds': 0,
            'success_rate': 0.0,
            'average_duration': 0.0,
            'job_stats': {}
        }
        
        total_duration = 0
        
        for build in builds:
            status = build.get('status', 'UNKNOWN')
            duration = build.get('duration', 0)
            job_name = build.get('job_name', 'unknown')
            
            # Count by status
            if status == 'SUCCESS':
                stats['successful_builds'] += 1
            elif status == 'FAILURE':
                stats['failed_builds'] += 1
            elif status == 'UNSTABLE':
                stats['unstable_builds'] += 1
            
            total_duration += duration
            
            # Job-specific stats
            if job_name not in stats['job_stats']:
                stats['job_stats'][job_name] = {
                    'total': 0,
                    'success': 0,
                    'failed': 0,
                    'avg_duration': 0
                }
            
            stats['job_stats'][job_name]['total'] += 1
            if status == 'SUCCESS':
                stats['job_stats'][job_name]['success'] += 1
            elif status == 'FAILURE':
                stats['job_stats'][job_name]['failed'] += 1
        
        # Calculate rates
        if stats['total_builds'] > 0:
            stats['success_rate'] = (stats['successful_builds'] / stats['total_builds']) * 100
            stats['average_duration'] = total_duration / stats['total_builds']
        
        # Calculate job-specific success rates
        for job_name, job_stats in stats['job_stats'].items():
            if job_stats['total'] > 0:
                job_stats['success_rate'] = (job_stats['success'] / job_stats['total']) * 100
        
        return stats
    
    def trigger_build(self, job_name: str, parameters: Dict = None) -> Dict:
        """Trigger a Jenkins build"""
        if not self.server:
            return {'status': 'error', 'message': 'Jenkins server not connected'}
        
        try:
            if parameters:
                queue_item = self.server.build_job(job_name, parameters)
            else:
                queue_item = self.server.build_job(job_name)
            
            return {
                'status': 'success',
                'message': f'Build triggered for job: {job_name}',
                'queue_item': queue_item
            }
            
        except jenkins.JenkinsException as e:
            return {
                'status': 'error',
                'message': f'Failed to trigger build: {str(e)}'
            }
    
    def get_job_health(self) -> Dict:
        """Get health status of monitored jobs"""
        if not self.server:
            return {}
        
        job_health = {}
        
        for job_name in self.config['jobs_to_monitor']:
            try:
                job_info = self.server.get_job_info(job_name)
                last_build = job_info.get('lastBuild')
                
                if last_build:
                    build_info = self.server.get_build_info(job_name, last_build['number'])
                    
                    job_health[job_name] = {
                        'status': job_info.get('color', 'unknown'),
                        'last_build_number': last_build['number'],
                        'last_build_status': build_info.get('result', 'UNKNOWN'),
                        'last_build_timestamp': datetime.fromtimestamp(
                            build_info['timestamp'] / 1000
                        ).isoformat(),
                        'health_score': self._calculate_health_score(job_name),
                        'url': job_info['url']
                    }
                else:
                    job_health[job_name] = {
                        'status': 'no_builds',
                        'message': 'No builds found'
                    }
                    
            except jenkins.JenkinsException as e:
                job_health[job_name] = {
                    'status': 'error',
                    'message': str(e)
                }
        
        return job_health
    
    def _calculate_health_score(self, job_name: str) -> int:
        """Calculate health score based on recent build success rate"""
        try:
            builds = self.get_recent_builds(hours=168)  # Last week
            job_builds = [b for b in builds if b['job_name'] == job_name]
            
            if not job_builds:
                return 0
            
            successful = len([b for b in job_builds if b['status'] == 'SUCCESS'])
            return int((successful / len(job_builds)) * 100)
            
        except Exception:
            return 0
    
    def _get_mock_builds(self) -> List[Dict]:
        """Return mock build data when Jenkins is unavailable"""
        mock_builds = [
            {
                'job_name': 'frontend-build',
                'build_number': 142,
                'status': 'SUCCESS',
                'timestamp': datetime.now().isoformat(),
                'duration': 180,
                'url': 'http://localhost:8080/job/frontend-build/142/',
                'description': 'Frontend deployment to staging',
                'changes': [
                    {
                        'author': 'John Doe',
                        'message': 'Fix responsive layout issues',
                        'files': ['src/components/Header.js', 'src/styles/main.css']
                    }
                ]
            },
            {
                'job_name': 'backend-api',
                'build_number': 98,
                'status': 'SUCCESS',
                'timestamp': (datetime.now() - timedelta(hours=2)).isoformat(),
                'duration': 240,
                'url': 'http://localhost:8080/job/backend-api/98/',
                'description': 'API deployment with new endpoints',
                'changes': [
                    {
                        'author': 'Jane Smith',
                        'message': 'Add user authentication endpoint',
                        'files': ['src/routes/auth.py', 'tests/test_auth.py']
                    }
                ]
            }
        ]
        
        return mock_builds

    def save_builds_to_database(self):
        """Save build information to SQLite database"""
        builds = self.get_recent_builds()
        
        conn = sqlite3.connect('data/dashboard.db')
        cursor = conn.cursor()
        
        # Create builds table if it doesn't exist
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS builds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_name TEXT NOT NULL,
                build_number INTEGER NOT NULL,
                status TEXT NOT NULL,
                timestamp DATETIME NOT NULL,
                duration REAL NOT NULL,
                url TEXT,
                description TEXT,
                UNIQUE(job_name, build_number)
            )
        ''')
        
        for build in builds:
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO builds 
                    (job_name, build_number, status, timestamp, duration, url, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    build['job_name'],
                    build['build_number'],
                    build['status'],
                    build['timestamp'],
                    build['duration'],
                    build['url'],
                    build['description']
                ))
            except sqlite3.Error as e:
                print(f"Error inserting build data: {e}")
        
        conn.commit()
        conn.close()

if __name__ == '__main__':
    # Example usage
    jenkins_agent = JenkinsAgent()
    
    # Get recent builds
    builds = jenkins_agent.get_recent_builds()
    print(f"Found {len(builds)} recent builds")
    
    # Get build statistics
    stats = jenkins_agent.get_build_statistics()
    print(f"Success rate: {stats['success_rate']:.1f}%")
    
    # Save to database
    jenkins_agent.save_builds_to_database()
    print("Build data saved to database")