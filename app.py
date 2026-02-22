from flask import Flask, jsonify
import threading
import multiprocessing
import time
import math
import psutil
import os
import requests

app = Flask(__name__)

# Simple in-memory mock of GCP autoscaler state for demo/testing
GCP_STATE = {
    "template_name": "autoscale-template-prod",
    "instance_count": 1,
    "min_instances": 1,
    "max_instances": 5,
    "scaling_events": 0,
    "status": "active"
}
GCP_LOCK = threading.Lock()

def cpu_stress(duration=10, target_load=0.8):
    end_time = time.time() + duration
    interval = 0.1  # 100ms control window

    while time.time() < end_time:
        start = time.time()

        # Busy work for target_load % of interval
        while (time.time() - start) < interval * target_load:
            math.sqrt(12345)

        # Sleep for remaining interval
        time.sleep(interval * (1 - target_load))

@app.route("/")
def home():
    return """
        <link rel="stylesheet" href="/static/dist/tailwind.css">
        <div class="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100" style="margin: 0 auto; padding: 1rem 2rem;">
            <div style="max-width: 1200px; margin: 0 auto;">
                <header class="mb-4">
                    <h1 class="text-2xl font-bold text-slate-800">Assignment 2 - Use AWS/GCP/Any Other Public Cloud Service to Create a VM to Leverage Auto Scaling and Security</h1>
                    <p class="mt-2 text-slate-600">This demo simulates CPU load on a VM so you can test autoscaling and security configuration in a public cloud environment.</p>
                    <div class="mt-3 flex items-center justify-between">
                        <p class="text-sm text-slate-500">Name: <span class="font-medium text-slate-700">Tanmay Sarkar</span> &nbsp; | &nbsp; Roll: <span class="font-medium text-slate-700">g25ai1050</span></p>
                        <div class="flex gap-6 items-center">
                            <button id="stressBtn" onclick="startStress()" class="group relative px-8 py-3 font-bold text-white rounded-xl shadow-lg bg-gradient-to-br from-red-500 via-red-550 to-red-600 hover:from-red-600 hover:via-red-650 hover:to-red-700 hover:shadow-2xl transform hover:scale-110 hover:-translate-y-1 transition-all duration-300 ease-out overflow-hidden">
                                <span class="absolute inset-0 bg-white opacity-0 group-hover:opacity-10 transition-opacity duration-300"></span>
                                <span class="relative flex items-center gap-2">
                                    <svg class="w-5 h-5 animate-pulse group-hover:animate-bounce" fill="currentColor" viewBox="0 0 20 20"><path d="M13 6a3 3 0 11-6 0 3 3 0 016 0zM18 8a2 2 0 11-4 0 2 2 0 014 0zM14 15a4 4 0 00-8 0v1h8v-1zM6 8a2 2 0 11-4 0 2 2 0 014 0zM16 18v-3a5.972 5.972 0 00-.75-2.906A3.005 3.005 0 0119 15v3h-3zM4.75 12.094A5.973 5.973 0 004 15v3H1v-3a3 3 0 013.75-2.906z"/></svg>
                                    Spike CPU
                                </span>
                            </button>
                            <div class="w-px h-8 bg-gradient-to-b from-transparent via-slate-300 to-transparent"></div>
                            <button id="clearBtn" onclick="clearData()" class="group relative px-8 py-3 font-bold text-white rounded-xl shadow-lg bg-gradient-to-br from-blue-500 via-blue-550 to-blue-600 hover:from-blue-600 hover:via-blue-650 hover:to-blue-700 hover:shadow-2xl transform hover:scale-110 hover:-translate-y-1 transition-all duration-300 ease-out overflow-hidden">
                                <span class="absolute inset-0 bg-white opacity-0 group-hover:opacity-10 transition-opacity duration-300"></span>
                                <span class="relative flex items-center gap-2">
                                    <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v6a1 1 0 102 0V8a1 1 0 00-1-1z" clip-rule="evenodd"/></svg>
                                    Clear
                                </span>
                            </button>
                        </div>
                    </div>
                    <div id="status" class="mt-2 text-xs text-slate-600 font-medium h-4"></div>
                </header>

                <div class="flex flex-row gap-4">
                    <div class="flex-1 bg-white rounded-lg shadow p-4">
                        <h3 id="instanceName" class="text-sm text-slate-600 mb-2">Instance: Loading...</h3>
                        <canvas id="cpuChart" width="600" height="300"></canvas>
                    </div>

                    <div class="w-80 space-y-3">
                        <div class="bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg shadow p-4 border-l-4 border-blue-500">
                            <h3 class="text-sm font-bold text-blue-900">GCP Instance Template</h3>
                            <p id="gcp-template" class="mt-2 text-lg font-semibold text-blue-700">—</p>
                            <p class="mt-1 text-xs text-blue-600">Auto Scaling Group active</p>
                        </div>
                        <div class="bg-gradient-to-br from-green-50 to-green-100 rounded-lg shadow p-4 border-l-4 border-green-500">
                            <h3 class="text-sm font-bold text-green-900">Running Instances</h3>
                            <p id="gcp-instances" class="mt-2 text-lg font-semibold text-green-700">1</p>
                            <p class="mt-1 text-xs text-green-600">Min: 1 | Max: 5</p>
                        </div>
                        <div class="bg-gradient-to-br from-purple-50 to-purple-100 rounded-lg shadow p-4 border-l-4 border-purple-500">
                            <h3 class="text-sm font-bold text-purple-900">Scaling Events</h3>
                            <p id="gcp-scaling" class="mt-2 text-lg font-semibold text-purple-700">0</p>
                            <p class="mt-1 text-xs text-purple-600">Last: —</p>
                        </div>
                    </div>
                </div>

                <div class="mt-6 space-y-4">
                    <div class="bg-yellow-50 border-l-4 border-yellow-400 p-3 rounded text-sm text-yellow-800">
                        <strong>GCP Integration:</strong> Configure your Auto Scaling Group in GCP Console. When CPU exceeds 70% for 2 mins, GCP will spin up new instances from this template.
                    </div>

                    <div class="text-sm text-slate-600">
                        <strong>Instructions:</strong> Click "Spike CPU" to create a short CPU load across all cores (approx 10s). Monitor the chart to observe utilization.
                    </div>
                </div>
            </div>
        </div>

        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <script>
        const ctx = document.getElementById('cpuChart').getContext('2d');
        const cpuData = {
            labels: [],
            datasets: [{
                                label: 'CPU Usage (%)',
                                data: [],
                                borderColor: 'rgb(239 68 68)',
                                backgroundColor: 'rgb(239 68 68)',
                                tension: 0.2,
                                pointRadius: 2,
                                fill: false
            }]
        };

        const chart = new Chart(ctx, {
            type: 'line',
            data: cpuData,
            options: {
                animation: false,
                scales: {
                    y: {
                        min: 0,
                        max: 100,
                        ticks: {
                            callback: function(value) { return value + '%'; }
                        }
                    }
                },
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                let label = context.dataset.label || '';
                                if (label) label += ': ';
                                if (context.parsed && context.parsed.y !== null) {
                                    label += context.parsed.y + '%';
                                }
                                return label;
                            }
                        }
                    }
                }
            }
        });

        function updateCPU() {
            fetch('/cpu')
                .then(response => response.json())
                .then(data => {
                    const now = new Date().toLocaleTimeString();
                    cpuData.labels.push(now);
                    cpuData.datasets[0].data.push(data.cpu);

                    // update dataset label so legend shows current numeric value
                    const cpuVal = Number(data.cpu).toFixed(1);
                    cpuData.datasets[0].label = `CPU Usage (%) - ${cpuVal}%`;

                    // update status text briefly
                    const statusEl = document.getElementById('status');
                    if (statusEl) { statusEl.textContent = `Latest CPU: ${cpuVal}%`; }

                    if (cpuData.labels.length > 20) {
                        cpuData.labels.shift();
                        cpuData.datasets[0].data.shift();
                    }

                    chart.update();
                });
        }

        function startStress() {
            const btn = document.getElementById('stressBtn');
            if (btn) { btn.disabled = true; btn.textContent = 'Spiking...'; }
            fetch('/stress')
                .then(r => r.json())
                .then(resp => {
                    const statusEl = document.getElementById('status');
                    if (statusEl) statusEl.textContent = resp.status;
                }).catch(err => {
                    const statusEl = document.getElementById('status');
                    if (statusEl) statusEl.textContent = 'Error starting stress';
                }).finally(() => {
                    setTimeout(() => {
                        if (btn) { btn.disabled = false; btn.textContent = 'Spike CPU'; }
                    }, 11000);
                });
        }

        function clearData() {
            cpuData.labels = [];
            cpuData.datasets[0].data = [];
            chart.update();
            const statusEl = document.getElementById('status');
            if (statusEl) statusEl.textContent = 'Chart cleared';
        }

        function updateGCPDashboard() {
            fetch('/gcp-status')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('gcp-template').textContent = data.template_name || 'demo-template-1';
                    document.getElementById('gcp-instances').textContent = data.instance_count || '1';
                    document.getElementById('gcp-scaling').textContent = data.scaling_events || '0';
                }).catch(err => {
                    console.log('GCP info unavailable (demo mode)');
                });
        }

        setInterval(updateCPU, 1000);
        setInterval(updateGCPDashboard, 5000);
        updateGCPDashboard();
        
        function updateInstance() {
            fetch('/instance')
                .then(r => r.json())
                .then(data => {
                    const el = document.getElementById('instanceName');
                    if (el) el.innerText = 'Instance: ' + (data.instance || 'Local Machine');
                }).catch(() => {
                    const el = document.getElementById('instanceName');
                    if (el) el.innerText = 'Instance: Local Machine';
                });
        }

        setInterval(updateInstance, 2000);
        updateInstance();
    </script>
    """

@app.route("/cpu")
def cpu():
    # short non-blocking sample so UI updates smoothly
    return jsonify({"cpu": psutil.cpu_percent(interval=0.1)})

@app.route("/gcp-status")
def gcp_status():
    return jsonify(get_gcp_status_data())


def get_instance_name():
    try:
        response = requests.get(
            "http://metadata.google.internal/computeMetadata/v1/instance/name",
            headers={"Metadata-Flavor": "Google"},
            timeout=1
        )
        return response.text
    except Exception:
        return "Local Machine"


@app.route("/instance")
def instance():
    # Combine instance metadata with autoscaling status
    gcp = get_gcp_status_data()
    return jsonify({
        "instance": get_instance_name(),
        "template_name": gcp.get("template_name"),
        "instance_count": gcp.get("instance_count"),
        "scaling_events": gcp.get("scaling_events"),
        "status": gcp.get("status")
    })


def get_gcp_status_data():
    # Return a snapshot of the mock GCP state (thread-safe)
    with GCP_LOCK:
        return dict(GCP_STATE)


def simulate_scale_out():
    # Simulate adding one instance (scale out) and increment scaling events
    with GCP_LOCK:
        if GCP_STATE["instance_count"] < GCP_STATE["max_instances"]:
            GCP_STATE["instance_count"] += 1
            GCP_STATE["scaling_events"] += 1


def schedule_scale_down(delay=30):
    # After `delay` seconds, scale back down to min_instances
    def _down():
        time.sleep(delay)
        with GCP_LOCK:
            GCP_STATE["instance_count"] = GCP_STATE["min_instances"]
    t = threading.Thread(target=_down)
    t.daemon = True
    t.start()

@app.route("/stress")
def stress():
    core_count = os.cpu_count()

    # Use processes instead of threads so CPU-bound work uses multiple cores
    processes = []
    for _ in range(core_count):
        p = multiprocessing.Process(target=cpu_stress)
        p.daemon = True
        p.start()
        processes.append(p)

    # Simulate a scaling event in the mock GCP state
    simulate_scale_out()
    # schedule a scale-down back to min after a grace period (demo)
    schedule_scale_down(delay=30)

    return jsonify({
        "status": f"CPU stressed to ~80% on {core_count} cores for 10 seconds",
        "simulated_gcp": get_gcp_status_data()
    })


@app.route("/health")
def health():
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
