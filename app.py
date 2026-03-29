from flask import Flask, jsonify
import threading
import multiprocessing
import time
import math
import psutil
import os
import requests

from googleapiclient import discovery

app = Flask(__name__)

# 🔹 CONFIG (CHANGE THIS)
PROJECT = "neat-domain-486810-s1"
ZONE = "asia-south1-c"
INSTANCE_GROUP = "instance-group-1-t7nq"

compute = discovery.build("compute", "v1")


def cpu_stress(duration=120, target_load=0.95):
    end_time = time.time() + duration
    interval = 0.05

    while time.time() < end_time:
        start = time.time()

        while (time.time() - start) < interval * target_load:
            math.sqrt(123456)

        time.sleep(interval * (1 - target_load))


@app.route("/")
def home():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>GCP Autoscaling Visualizer</title>

<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script src="https://cdn.tailwindcss.com"></script>

<style>
body {
  background: radial-gradient(circle at top, #1a1f2b, #0f1117);
}
.glass {
  background: rgba(255,255,255,0.08);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255,255,255,0.12);
}
.glow {
  box-shadow: 0 0 30px rgba(26,115,232,0.25);
}

@keyframes vmEnter {
  from {
    opacity: 0;
    transform: translateY(20px) scale(0.96);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.vm-enter {
  animation: vmEnter 0.5s ease-out forwards;
}

.vm-starting {
  box-shadow: 0 0 0 rgba(34,197,94,0.6);
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(34,197,94,0.4); }
  70% { box-shadow: 0 0 0 14px rgba(34,197,94,0); }
  100% { box-shadow: 0 0 0 0 rgba(34,197,94,0); }
}
</style>
</head>

<body class="text-slate-100 h-screen overflow-hidden">

<div class="p-6 h-full flex flex-col gap-4">

<!-- HEADER -->
<header class="flex justify-between items-center">
  <div>
    <h1 class="text-2xl font-bold text-blue-400 tracking-wide">
      Google Cloud • Compute Engine
    </h1>
    <p class="text-sm text-slate-400">
      Autoscaling Visualization Dashboard
    </p>
  </div>

  <div class="text-right text-lg text-white font-semibold">
    <p>Tanmay Sarkar</p>
    <p class="text-xs">G25AI1050</p>
  </div>
</header>

<!-- MAIN GRID -->
<div class="grid grid-cols-1 lg:grid-cols-4 gap-4 flex-1">

<!-- LEFT -->
<div class="lg:col-span-3 flex flex-col gap-4">

<!-- CPU -->
<div class="glass rounded-2xl p-5 glow">
  <div class="flex justify-between mb-3">
    <h2 class="font-semibold tracking-wide">CPU Utilization</h2>
    <span id="instanceName" class="text-sm text-slate-400">Instance: —</span>
  </div>
  <canvas id="cpuChart" height="120"></canvas>
</div>

<!-- VMs -->
<div class="glass rounded-2xl p-5">
  <h2 class="font-semibold mb-4">Virtual Machines</h2>
  <div id="vmContainer" class="grid grid-cols-2 md:grid-cols-3 gap-4"></div>
</div>

</div>

<!-- RIGHT -->
<div class="flex flex-col gap-4">

<div class="glass rounded-2xl p-5">
  <p class="text-xs text-slate-400">Instance Template</p>
  <p id="gcp-template" class="text-lg font-semibold">—</p>
</div>

<div class="glass rounded-2xl p-5">
  <p class="text-xs text-slate-400">Running Instances</p>
  <p id="gcp-instances" class="text-3xl font-bold text-blue-400">1</p>
</div>

<div class="glass rounded-2xl p-5">
  <p class="text-xs text-slate-400">Scaling Events</p>
  <p id="gcp-scaling" class="text-2xl font-semibold">0</p>
  <p id="scaleText" class="text-sm mt-2 text-slate-400">Stable</p>
</div>

<button onclick="startStress()"
class="mt-auto bg-gradient-to-r from-blue-600 to-cyan-500
hover:scale-[1.02] transition-all duration-300
text-white py-4 rounded-2xl font-bold shadow-xl">
Trigger CPU Spike
</button>

</div>
</div>
</div>

<script>
let vmState = [];
const ctx = document.getElementById('cpuChart').getContext('2d');

const chart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [{
      label: 'CPU Utilization',
      data: [],
      borderColor: '#1a73e8',
      backgroundColor: 'rgba(26,115,232,0.2)',
      fill: true,
      tension: 0.35,
      borderWidth: 2,
      pointRadius: 0,
      yAxisID: 'y'
    },

      // 🔴 Autoscaling Threshold
      {
        label: 'Scaling Threshold (75%)',
        data: [],
        borderColor: '#ef4444',
        borderDash: [6, 6],
        borderWidth: 2,
        pointRadius: 0,
        fill: false,
        yAxisID: 'y'
      },

      // 🟢 Instance Count
      {
        label: 'Running Instances',
        data: [],
        borderColor: '#22c55e',
        backgroundColor: 'rgba(34,197,94,0.2)',
        tension: 0.2,
        borderWidth: 2,
        pointRadius: 3,
        yAxisID: 'y1'
      }]
  },
  options: {
    animation: false,
    responsive: true,

    plugins: {
      legend: {
        labels: {
          color: '#cbd5f5',
          font: { size: 12 }
        }
      },
      tooltip: {
        mode: 'index',
        intersect: false
      }
    },

    scales: {
      y: {
        position: 'left',
        min: 0,
        max: 100,
        ticks: { color: '#94a3b8' },
        title: {
          display: true,
          text: 'CPU Utilization (%)',
          color: '#94a3b8'
        }
      },

      y1: {
        position: 'right',
        min: 0,
        max: 6,
        grid: { drawOnChartArea: false },
        ticks: {
          stepSize: 1,
          color: '#94a3b8'
        },
        title: {
          display: true,
          text: 'Instance Count',
          color: '#94a3b8'
        }
      },

      x: {
        ticks: { color: '#94a3b8' }
      }
    }
  }
});

const SCALE_THRESHOLD = 75;

function updateCPU(){
  Promise.all([
    fetch('/cpu').then(r=>r.json()),
    fetch('/gcp-status').then(r=>r.json())
  ]).then(([cpuData, gcpData])=>{

    const time = new Date().toLocaleTimeString();

    chart.data.labels.push(time);

    // CPU %
    chart.data.datasets[0].data.push(cpuData.cpu);
    chart.data.datasets[0].label = "CPU Utilization (" + cpuData.cpu + "%)";

    // Threshold (flat line)
    chart.data.datasets[1].data.push(SCALE_THRESHOLD);

    // Instance Count
    chart.data.datasets[2].data.push(gcpData.instance_count);
    chart.data.datasets[2].label = "Running Instances (" + gcpData.instance_count + ")";

    if(chart.data.labels.length > 25){
      chart.data.labels.shift();
      chart.data.datasets.forEach(d => d.data.shift());
    }

    chart.update();
  });
}

function updateGCP(){
    fetch('/gcp-status').then(r=>r.json()).then(d=>{
    document.getElementById('gcp-template').innerText = d.template_name;
    document.getElementById('gcp-instances').innerText = d.instance_count;
    document.getElementById('gcp-scaling').innerText = d.scaling_events;
    document.getElementById('scaleText').innerText =
        d.scale_direction === 'scaling-out' ? 'Scaling Out…' : 'Stable';

    renderVMs(d.instance_count);

    const isScalingOut = d.scale_direction === 'scaling-out';

        // spinner + text
        if (isScalingOut) {
            scaleSpinner.classList.remove('hidden');
            scaleText.innerText = 'Scaling Out…';
        } else {
            scaleSpinner.classList.add('hidden');
            scaleText.innerText = 'Stable';
        }

        // render VMs cleanly
        renderVMs(d.instance_count, d.template_name);

        // remember direction
        lastScaleDirection = d.scale_direction;
    });
}



function renderVMs(count, templateName = 'autoscale-template-prod') {
  const box = document.getElementById('vmContainer');

  /* 🔽 SCALE DOWN: remove extra VMs */
  if (vmState.length > count) {
    vmState = vmState.slice(0, count);
  }

  /* 🔼 SCALE UP: add STARTING VMs */
  while (vmState.length < count) {
    vmState.push({
      name: null,
      status: 'STARTING'
    });

    const vmIndex = vmState.length - 1;

    /* simulate VM boot time */
    setTimeout(() => {
      if (vmState[vmIndex]) {
        vmState[vmIndex] = {
          name: `vm-${vmIndex + 1}`,
          status: 'RUNNING'
        };
        renderVMs(count, templateName);
      }
    }, 1500); // 1.5s boot delay
  }

  /* 🎨 RENDER */
  box.innerHTML = '';

  vmState.forEach((vm, index) => {
    const isStarting = vm.status === 'STARTING';

    box.innerHTML += `
      <div class="glass rounded-xl p-4 transition-all
                  ${isStarting ? 'vm-enter vm-starting animate-pulse' : ''}">
        <p class="font-semibold text-sm">
          ${vm.name ?? 'Initializing…'}
        </p>
        <p class="text-xs text-slate-400 mt-1">
          Template: ${templateName}
        </p>
        <p class="text-xs mt-2 ${
          isStarting ? 'text-yellow-400' : 'text-green-400'
        }">
          ${vm.status}
        </p>
      </div>
    `;
  });
}

function startStress(){ fetch('/stress'); }

function updateInstance(){
  fetch('/instance').then(r=>r.json()).then(d=>{

    document.getElementById('instanceName').innerText =
      'Instance: ' + d.instance;

    // Assign real instance name to first VM
    if (vmState.length > 0) {
      vmState[0].name = d.instance;
      vmState[0].status = 'RUNNING';
      document.getElementById('tpl-0').innerText =
        d.template_name || 'Local Template';
    }

    // Any scaled instances inherit template name
    for (let i = 1; i < vmState.length; i++) {
      vmState[i].name = `${d.instance || 'local'}-${i + 1}`;
      vmState[i].status = 'RUNNING';
      const el = document.getElementById(`tpl-${i}`);
      if (el) el.innerText = d.template_name || 'Local Template';
    }
  });
}

setInterval(updateCPU,1000);
setInterval(updateGCP,3000);
setInterval(updateInstance,2000);
</script>

</body>
</html>
"""


@app.route("/cpu")
def cpu():
    # short non-blocking sample so UI updates smoothly
    return jsonify({"cpu": psutil.cpu_percent(interval=0.1)})



@app.route("/gcp-status")
def gcp_status():
    count = get_instance_count()

    return jsonify({
        "template_name": INSTANCE_GROUP,
        "instance_count": count,
        "scaling_events": "real",
        "status": "active",
        "scale_direction": "scaling-out" if count > 1 else "stable"
    })


def get_instance_count():
    try:
        result = compute.instanceGroupManagers().get(
            project=PROJECT,
            zone=ZONE,
            instanceGroupManager=INSTANCE_GROUP
        ).execute()

        return result.get("targetSize", 0)

    except Exception as e:
        print("GCP ERROR:", e)
        return 0


@app.route("/instance")
def instance():
    try:
        name = requests.get(
            "http://metadata.google.internal/computeMetadata/v1/instance/name",
            headers={"Metadata-Flavor": "Google"},
            timeout=1,
        ).text
    except:
        name = "Local VM"

    return jsonify({
        "instance": name
    })

@app.route("/stress")
def stress():
    core_count = os.cpu_count()

    processes = []

    # 🔥 Run on ALL cores with HIGH load for LONG duration
    for _ in range(core_count):
        p = multiprocessing.Process(
            target=cpu_stress,
            args=(120, 0.95)   # 120 sec, 95% load
        )
        p.daemon = True
        p.start()
        processes.append(p)

    return jsonify({
        "status": f"CPU stressed ~95% on {core_count} cores for 120 seconds"
    })

@app.route("/health")
def health():
    return "OK", 200

@app.route("/scale", methods=["POST"])
def real_scale():
    print("⚡ Scaling triggered")

    # 🔥 REAL MIGRATION
    os.system("bash /app/migrate.sh")

    return "Scaling triggered"

@app.route("/scale-down", methods=["POST"])
def scale_down():
    print("⬇ Scaling down")

    return "Scaled down"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
