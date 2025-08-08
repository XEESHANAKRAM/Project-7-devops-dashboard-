// Dashboard JavaScript for DevOps Dashboard

class DevOpsDashboard {
    constructor() {
        this.deploymentChart = null;
        this.infrastructureChart = null;
        this.refreshInterval = 30000; // 30 seconds
        
        this.init();
    }
    
    init() {
        this.initCharts();
        this.loadDashboardData();
        this.startAutoRefresh();
    }
    
    async loadDashboardData() {
        try {
            // Load all data in parallel
            const [deployments, builds, metrics, infrastructure] = await Promise.all([
                this.fetchDeployments(),
                this.fetchBuilds(),
                this.fetchMetrics(),
                this.fetchInfrastructure()
            ]);
            
            this.updateOverviewCards(deployments, builds, metrics);
            this.updateDeploymentsTable(deployments);
            this.updateBuildsTable(builds);
            this.updateCharts(deployments, infrastructure);
            
            // Update last refresh time
            document.getElementById('last-update').textContent = 
                `Last updated: ${new Date().toLocaleTimeString()}`;
                
        } catch (error) {
            console.error('Error loading dashboard data:', error);
            this.showError('Failed to load dashboard data');
        }
    }
    
    async fetchDeployments() {
        const response = await fetch('/api/deployments');
        return response.json();
    }
    
    async fetchBuilds() {
        const response = await fetch('/api/jenkins/builds');
        return response.json();
    }
    
    async fetchMetrics() {
        const response = await fetch('/api/metrics');
        return response.json();
    }
    
    async fetchInfrastructure() {
        const response = await fetch('/api/infrastructure');
        return response.json();
    }
    
    updateOverviewCards(deployments, builds, metrics) {
        // Total deployments
        document.getElementById('total-deployments').textContent = deployments.length;
        
        // Success rate
        const successfulDeployments = deployments.filter(d => d.status === 'success').length;
        const successRate = deployments.length > 0 ? 
            Math.round((successfulDeployments / deployments.length) * 100) : 0;
        document.getElementById('success-rate').textContent = `${successRate}%`;
        
        // Active services (unique services deployed in last hour)
        const hourAgo = new Date(Date.now() - 3600000);
        const recentDeployments = deployments.filter(d => 
            new Date(d.timestamp) > hourAgo && d.status === 'success'
        );
        const uniqueServices = new Set(recentDeployments.map(d => d.service_name));
        document.getElementById('active-services').textContent = uniqueServices.size;
        
        // Average build time
        const avgDuration = builds.length > 0 ? 
            builds.reduce((sum, b) => sum + b.duration, 0) / builds.length : 0;
        const avgMinutes = Math.round(avgDuration / 60);
        document.getElementById('avg-build-time').textContent = `${avgMinutes}m`;
    }
    
    updateDeploymentsTable(deployments) {
        const tableBody = document.getElementById('deployments-table');
        tableBody.innerHTML = '';
        
        deployments.slice(0, 10).forEach(deployment => {
            const row = document.createElement('tr');
            row.className = 'hover:bg-gray-50';
            
            const statusColor = this.getStatusColor(deployment.status);
            const statusIcon = this.getStatusIcon(deployment.status);
            
            row.innerHTML = `
                <td class="px-6 py-4 whitespace-nowrap">
                    <div class="text-sm font-medium text-gray-900">${deployment.service_name}</div>
                    <div class="text-sm text-gray-500">v${deployment.version}</div>
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                    <span class="inline-flex px-2 py-1 text-xs font-semibold rounded-full bg-gray-100 text-gray-800">
                        ${deployment.environment}
                    </span>
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                    <span class="inline-flex items-center px-2 py-1 text-xs font-semibold rounded-full ${statusColor}">
                        <i class="${statusIcon} mr-1"></i>
                        ${deployment.status}
                    </span>
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    ${this.formatTimestamp(deployment.timestamp)}
                </td>
            `;
            
            tableBody.appendChild(row);
        });
    }
    
    updateBuildsTable(builds) {
        const tableBody = document.getElementById('builds-table');
        tableBody.innerHTML = '';
        
        builds.slice(0, 10).forEach(build => {
            const row = document.createElement('tr');
            row.className = 'hover:bg-gray-50';
            
            const statusColor = this.getStatusColor(build.status);
            const statusIcon = this.getStatusIcon(build.status);
            
            row.innerHTML = `
                <td class="px-6 py-4 whitespace-nowrap">
                    <div class="text-sm font-medium text-gray-900">${build.job_name}</div>
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    #${build.build_number}
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                    <span class="inline-flex items-center px-2 py-1 text-xs font-semibold rounded-full ${statusColor}">
                        <i class="${statusIcon} mr-1"></i>
                        ${build.status}
                    </span>
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    ${Math.round(build.duration / 60)}m ${Math.round(build.duration % 60)}s
                </td>
            `;
            
            tableBody.appendChild(row);
        });
    }
    
    initCharts() {
        // Deployment Trends Chart
        const deploymentCtx = document.getElementById('deploymentChart').getContext('2d');
        this.deploymentChart = new Chart(deploymentCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Successful Deployments',
                    data: [],
                    borderColor: 'rgb(34, 197, 94)',
                    backgroundColor: 'rgba(34, 197, 94, 0.1)',
                    tension: 0.4
                }, {
                    label: 'Failed Deployments',
                    data: [],
                    borderColor: 'rgb(239, 68, 68)',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                },
                plugins: {
                    legend: {
                        position: 'top'
                    },
                    title: {
                        display: true,
                        text: 'Deployment Trends (Last 24 Hours)'
                    }
                }
            }
        });
        
        // Infrastructure Health Chart
        const infraCtx = document.getElementById('infrastructureChart').getContext('2d');
        this.infrastructureChart = new Chart(infraCtx, {
            type: 'doughnut',
            data: {
                labels: ['CPU Usage', 'Memory Usage', 'Disk Usage'],
                datasets: [{
                    data: [0, 0, 0],
                    backgroundColor: [
                        'rgba(59, 130, 246, 0.8)',
                        'rgba(16, 185, 129, 0.8)',
                        'rgba(245, 158, 11, 0.8)'
                    ],
                    borderColor: [
                        'rgb(59, 130, 246)',
                        'rgb(16, 185, 129)',
                        'rgb(245, 158, 11)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    },
                    title: {
                        display: true,
                        text: 'Average Infrastructure Usage'
                    }
                }
            }
        });
    }
    
    updateCharts(deployments, infrastructure) {
        // Update deployment trends
        const last24Hours = this.generateHourlyLabels();
        const successData = new Array(24).fill(0);
        const failureData = new Array(24).fill(0);
        
        const oneDayAgo = new Date(Date.now() - 24 * 3600000);
        
        deployments.forEach(deployment => {
            const deployTime = new Date(deployment.timestamp);
            if (deployTime > oneDayAgo) {
                const hourIndex = 23 - Math.floor((Date.now() - deployTime.getTime()) / 3600000);
                if (hourIndex >= 0 && hourIndex < 24) {
                    if (deployment.status === 'success') {
                        successData[hourIndex]++;
                    } else if (deployment.status === 'failed') {
                        failureData[hourIndex]++;
                    }
                }
            }
        });
        
        this.deploymentChart.data.labels = last24Hours;
        this.deploymentChart.data.datasets[0].data = successData;
        this.deploymentChart.data.datasets[1].data = failureData;
        this.deploymentChart.update();
        
        // Update infrastructure chart
        if (infrastructure.length > 0) {
            const avgCpu = infrastructure.reduce((sum, s) => sum + s.cpu_usage, 0) / infrastructure.length;
            const avgMemory = infrastructure.reduce((sum, s) => sum + s.memory_usage, 0) / infrastructure.length;
            const avgDisk = infrastructure.reduce((sum, s) => sum + s.disk_usage, 0) / infrastructure.length;
            
            this.infrastructureChart.data.datasets[0].data = [avgCpu, avgMemory, avgDisk];
            this.infrastructureChart.update();
        }
    }
    
    generateHourlyLabels() {
        const labels = [];
        const now = new Date();
        
        for (let i = 23; i >= 0; i--) {
            const hour = new Date(now.getTime() - i * 3600000);
            labels.push(hour.toLocaleTimeString('en-US', { 
                hour: '2-digit', 
                minute: '2-digit',
                hour12: false 
            }));
        }
        
        return labels;
    }
    
    getStatusColor(status) {
        switch (status.toLowerCase()) {
            case 'success':
                return 'bg-green-100 text-green-800';
            case 'failed':
            case 'failure':
                return 'bg-red-100 text-red-800';
            case 'pending':
            case 'running':
                return 'bg-yellow-100 text-yellow-800';
            case 'unstable':
                return 'bg-orange-100 text-orange-800';
            default:
                return 'bg-gray-100 text-gray-800';
        }
    }
    
    getStatusIcon(status) {
        switch (status.toLowerCase()) {
            case 'success':
                return 'fas fa-check-circle';
            case 'failed':
            case 'failure':
                return 'fas fa-times-circle';
            case 'pending':
            case 'running':
                return 'fas fa-clock';
            case 'unstable':
                return 'fas fa-exclamation-triangle';
            default:
                return 'fas fa-question-circle';
        }
    }
    
    formatTimestamp(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diffMs = now - date;
        
        if (diffMs < 60000) {
            return 'Just now';
        } else if (diffMs < 3600000) {
            const minutes = Math.floor(diffMs / 60000);
            return `${minutes}m ago`;
        } else if (diffMs < 86400000) {
            const hours = Math.floor(diffMs / 3600000);
            return `${hours}h ago`;
        } else {
            return date.toLocaleDateString();
        }
    }
    
    startAutoRefresh() {
        setInterval(() => {
            this.loadDashboardData();
        }, this.refreshInterval);
    }
    
    showError(message) {
        // Create error notification
        const errorDiv = document.createElement('div');
        errorDiv.className = 'fixed top-4 right-4 bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded z-50';
        errorDiv.innerHTML = `
            <div class="flex items-center">
                <i class="fas fa-exclamation-triangle mr-2"></i>
                <span>${message}</span>
                <button class="ml-4 text-red-700 hover:text-red-900" onclick="this.parentElement.parentElement.remove()">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;
        
        document.body.appendChild(errorDiv);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (errorDiv.parentElement) {
                errorDiv.remove();
            }
        }, 5000);
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    new DevOpsDashboard();
});
                