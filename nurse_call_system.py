import os
import csv
import json
from datetime import datetime
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 5002
LOG_FILE = "nurse_call_log.csv"

events = []

EVENT_NAME = {
    "normal_call": "普通呼叫",
    "emergency_call": "紧急呼叫",
    "water": "饮水提醒",
    "turn_over": "翻身提醒",
    "infusion_done": "输液完成",
    "cancel": "呼叫取消"
}

EVENT_LEVEL = {
    "normal_call": "一般",
    "emergency_call": "紧急",
    "water": "提醒",
    "turn_over": "提醒",
    "infusion_done": "一般",
    "cancel": "结束"
}


def write_log(event):
    file_exists = os.path.exists(LOG_FILE)

    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "time",
            "bed_id",
            "event_type",
            "event_name",
            "level",
            "status"
        ])

        if not file_exists:
            writer.writeheader()

        writer.writerow(event)


def add_event(event_type, bed_id):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    event_name = EVENT_NAME.get(event_type, "未知事件")
    level = EVENT_LEVEL.get(event_type, "一般")

    if event_type == "cancel":
        status = "已取消"
    else:
        status = "待处理"

    event = {
        "time": now,
        "bed_id": bed_id,
        "event_type": event_type,
        "event_name": event_name,
        "level": level,
        "status": status
    }

    events.insert(0, event)

    if len(events) > 20:
        events.pop()

    write_log(event)

    return event


def get_summary():
    emergency_count = 0
    pending_count = 0
    total_count = len(events)

    for item in events:
        if item["level"] == "紧急":
            emergency_count += 1
        if item["status"] == "待处理":
            pending_count += 1

    if emergency_count > 0:
        system_status = "紧急事件待处理"
    elif pending_count > 0:
        system_status = "存在待处理护理事件"
    else:
        system_status = "当前无待处理事件"

    return {
        "total_count": total_count,
        "pending_count": pending_count,
        "emergency_count": emergency_count,
        "system_status": system_status,
        "events": events
    }


HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>SC171 智慧病房一键呼叫系统</title>
    <style>
        body {
            font-family: Arial, "Microsoft YaHei", sans-serif;
            background: #f2f4f8;
            margin: 0;
            padding: 30px;
        }
        h1 {
            text-align: center;
            margin-bottom: 8px;
        }
        .subtitle {
            text-align: center;
            color: #666;
            margin-bottom: 25px;
        }
        .panel {
            max-width: 1000px;
            margin: 0 auto 20px auto;
            background: white;
            border-radius: 16px;
            padding: 25px;
            box-shadow: 0 3px 12px rgba(0,0,0,0.08);
        }
        .status {
            color: white;
            background: #2ecc71;
            border-radius: 14px;
            padding: 22px;
            font-size: 28px;
            text-align: center;
            margin-bottom: 20px;
        }
        .status.warning {
            background: #f39c12;
        }
        .status.danger {
            background: #e74c3c;
        }
        .bed-row {
            text-align: center;
            margin-bottom: 20px;
            font-size: 20px;
        }
        input {
            font-size: 20px;
            width: 80px;
            padding: 8px;
            text-align: center;
        }
        .buttons {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 14px;
        }
        button {
            border: none;
            border-radius: 12px;
            padding: 20px;
            font-size: 22px;
            color: white;
            cursor: pointer;
        }
        .normal { background: #3498db; }
        .emergency { background: #e74c3c; }
        .remind { background: #9b59b6; }
        .finish { background: #16a085; }
        .cancel { background: #7f8c8d; }
        button:hover {
            opacity: 0.85;
        }
        .summary {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 14px;
            margin-bottom: 20px;
        }
        .card {
            background: #f8f9fb;
            border-radius: 12px;
            padding: 18px;
            text-align: center;
        }
        .label {
            color: #666;
            font-size: 15px;
        }
        .value {
            font-size: 28px;
            font-weight: bold;
            margin-top: 8px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
        }
        th, td {
            border-bottom: 1px solid #eee;
            padding: 12px;
            text-align: center;
            font-size: 16px;
        }
        th {
            background: #f5f6fa;
        }
        .tag-emergency {
            color: #e74c3c;
            font-weight: bold;
        }
        .tag-normal {
            color: #3498db;
            font-weight: bold;
        }
        .tag-remind {
            color: #9b59b6;
            font-weight: bold;
        }
        .footer {
            max-width: 1000px;
            margin: 20px auto;
            text-align: center;
            color: #777;
        }
    </style>
</head>
<body>
    <h1>基于广和通 SC171 的智慧病房一键呼叫系统</h1>
    <div class="subtitle">实现病床呼叫、护理提醒、紧急报警和事件日志记录</div>

    <div class="panel">
        <div id="statusBox" class="status">当前无待处理事件</div>

        <div class="bed-row">
            当前病床号：
            <input id="bedId" value="01">
        </div>

        <div class="buttons">
            <button class="normal" onclick="sendEvent('normal_call')">普通呼叫</button>
            <button class="emergency" onclick="sendEvent('emergency_call')">紧急呼叫</button>
            <button class="remind" onclick="sendEvent('water')">饮水提醒</button>
            <button class="remind" onclick="sendEvent('turn_over')">翻身提醒</button>
            <button class="finish" onclick="sendEvent('infusion_done')">输液完成</button>
            <button class="cancel" onclick="sendEvent('cancel')">呼叫取消</button>
        </div>
    </div>

    <div class="panel">
        <div class="summary">
            <div class="card">
                <div class="label">事件总数</div>
                <div id="totalCount" class="value">0</div>
            </div>
            <div class="card">
                <div class="label">待处理事件</div>
                <div id="pendingCount" class="value">0</div>
            </div>
            <div class="card">
                <div class="label">紧急事件</div>
                <div id="emergencyCount" class="value">0</div>
            </div>
        </div>

        <table>
            <thead>
                <tr>
                    <th>时间</th>
                    <th>病床号</th>
                    <th>事件</th>
                    <th>等级</th>
                    <th>状态</th>
                </tr>
            </thead>
            <tbody id="eventTable">
            </tbody>
        </table>
    </div>

    <div class="footer">
        系统自动将护理事件记录到 nurse_call_log.csv，可用于后续护理记录查询。
    </div>

<script>
async function sendEvent(type) {
    const bedId = document.getElementById("bedId").value || "01";
    await fetch("/api/event?type=" + encodeURIComponent(type) + "&bed=" + encodeURIComponent(bedId));
    updateData();
}

async function updateData() {
    try {
        const res = await fetch("/api/status");
        const data = await res.json();

        document.getElementById("totalCount").innerText = data.total_count;
        document.getElementById("pendingCount").innerText = data.pending_count;
        document.getElementById("emergencyCount").innerText = data.emergency_count;

        const box = document.getElementById("statusBox");
        box.innerText = data.system_status;
        box.className = "status";

        if (data.emergency_count > 0) {
            box.classList.add("danger");
        } else if (data.pending_count > 0) {
            box.classList.add("warning");
        }

        const table = document.getElementById("eventTable");
        table.innerHTML = "";

        for (const item of data.events) {
            let levelClass = "tag-normal";
            if (item.level === "紧急") levelClass = "tag-emergency";
            if (item.level === "提醒") levelClass = "tag-remind";

            const row = `
                <tr>
                    <td>${item.time}</td>
                    <td>${item.bed_id}</td>
                    <td>${item.event_name}</td>
                    <td class="${levelClass}">${item.level}</td>
                    <td>${item.status}</td>
                </tr>
            `;
            table.innerHTML += row;
        }
    } catch (e) {
        const box = document.getElementById("statusBox");
        box.className = "status danger";
        box.innerText = "网页无法读取板端数据";
    }
}

setInterval(updateData, 1000);
updateData();
</script>
</body>
</html>
"""


class NurseCallHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/" or parsed.path == "/index":
            content = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        elif parsed.path == "/api/status":
            data = get_summary()
            content = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        elif parsed.path == "/api/event":
            query = parse_qs(parsed.query)
            event_type = query.get("type", ["normal_call"])[0]
            bed_id = query.get("bed", ["01"])[0]

            event = add_event(event_type, bed_id)
            content = json.dumps(event, ensure_ascii=False).encode("utf-8")

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        else:
            content = "404 Not Found".encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    def log_message(self, format, *args):
        return


def get_ip():
    try:
        import subprocess
        result = subprocess.check_output(
            "hostname -I",
            shell=True,
            stderr=subprocess.DEVNULL,
            timeout=3
        )
        ip = result.decode("utf-8", errors="ignore").strip()
        if ip:
            return ip.split()[0]
    except Exception:
        pass
    return "127.0.0.1"


if __name__ == "__main__":
    ip = get_ip()

    print("SC171 智慧病房一键呼叫系统启动中...")
    print("板子本机访问: http://127.0.0.1:{}".format(PORT))
    print("局域网访问:   http://{}:{}".format(ip, PORT))
    print("按 Ctrl + C 停止程序")

    server = HTTPServer(("0.0.0.0", PORT), NurseCallHandler)
    server.serve_forever()
