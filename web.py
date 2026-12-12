import sys
sys.path.append(r"D:/Lib/site-packages")

import glob
import html as html_lib
from flask import Flask, request
from netdev import load_devices, deploy_vlan, backup_config, get_diff_text

app = Flask(__name__)

DEVICE_FILE = "devices.txt"

CSS = """
* { box-sizing: border-box; }
body {
  margin: 0; padding: 36px 20px 60px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
  background: #f4f5f7; color: #1f2937; line-height: 1.65;
}
.wrap { max-width: 880px; margin: 0 auto; }
h1 { font-size: 23px; font-weight: 700; margin: 0 0 5px; letter-spacing: -.4px; }
.sub { font-size: 13px; color: #8a8f99; margin-bottom: 26px; }
.card {
  background: #fff; border: 1px solid #e5e7eb; border-radius: 12px;
  padding: 20px 22px; margin-bottom: 16px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04);
}
.card h2 {
  font-size: 12.5px; font-weight: 700; color: #9ca3af;
  margin: 0 0 14px; letter-spacing: 1px; text-transform: uppercase;
}
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th {
  text-align: left; font-weight: 600; color: #6b7280; font-size: 12.5px;
  padding: 0 10px 9px; border-bottom: 1px solid #e5e7eb;
}
td { padding: 12px 10px; border-bottom: 1px solid #f3f4f6; }
tbody tr:last-child td { border-bottom: none; }
tbody tr:hover { background: #fafbfc; }
.ip { font-family: "Cascadia Code", Consolas, monospace; font-size: 13px; color: #4b5563; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: 12px; font-weight: 600; }
.badge.ok { background: #e7f6ef; color: #067a52; }
.badge.off { background: #f3f4f6; color: #9ca3af; }
.form { display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: center; }
.field { display: flex; align-items: center; gap: 7px; }
label { font-size: 13px; color: #4b5563; white-space: nowrap; }
select, input[type=text] {
  font-family: inherit; font-size: 13.5px; padding: 7px 11px;
  border: 1px solid #d1d5db; border-radius: 8px; background: #fff; color: #1f2937;
}
select:focus, input:focus { outline: none; border-color: #9ca3af; }
button {
  font-family: inherit; font-size: 13.5px; font-weight: 600;
  padding: 8px 17px; border-radius: 8px; cursor: pointer;
  border: 1px solid #d1d5db; background: #fff; color: #374151;
}
button:hover { background: #f9fafb; }
button.primary { background: #1f2937; border-color: #1f2937; color: #fff; }
button.primary:hover { background: #111827; }
.alert { padding: 12px 15px; border-radius: 9px; font-size: 13.5px; font-weight: 500; }
.alert.ok { background: #e7f6ef; color: #06603f; border: 1px solid #b7e5cf; }
.alert.bad { background: #fdeaea; color: #a51f1f; border: 1px solid #f5c2c2; }
pre.diff {
  background: #0f172a; color: #cbd5e1; margin: 0;
  padding: 16px 18px; border-radius: 10px;
  font-family: "Cascadia Code", Consolas, "Courier New", monospace;
  font-size: 12.8px; line-height: 1.8; overflow-x: auto;
}
pre.diff .add { color: #6ee7b7; }
pre.diff .del { color: #fca5a5; }
.foot { text-align: center; font-size: 12px; color: #b6bac2; margin-top: 28px; }
"""

BAD_WORDS = ["失败", "找不到", "当前离线", "请填写", "只有", "至少"]


def find_device(name):
    for dev in load_devices(DEVICE_FILE):
        if dev["name"] == name:
            return dev
    return None


def colorize(text):
    lines = []
    for ln in text.split("\n"):
        safe = html_lib.escape(ln)
        if ln.startswith("+ "):
            lines.append("<span class='add'>" + safe + "</span>")
        elif ln.startswith("- "):
            lines.append("<span class='del'>" + safe + "</span>")
        else:
            lines.append(safe)
    return "\n".join(lines)


@app.route("/", methods=["GET", "POST"])
def index():
    result = ""
    diff_text = ""
    devices = load_devices(DEVICE_FILE)

    if request.method == "POST":
        action = request.form.get("action")
        target = request.form.get("device", "")
        dev = find_device(target)

        if dev is None:
            result = "找不到设备：" + target
        elif dev["status"] == "离线":
            result = "设备 " + target + " 当前离线，无法操作"
        elif action == "deploy":
            vlan_id = request.form.get("vlan_id", "").strip()
            vlan_name = request.form.get("vlan_name", "").strip()
            if vlan_id == "":
                result = "请填写 VLAN ID"
            elif deploy_vlan(dev, vlan_id, vlan_name):
                result = "[" + dev["name"] + "] 下发成功：VLAN " + vlan_id
            else:
                result = "[" + dev["name"] + "] 下发失败，请查看终端输出"
        elif action == "backup":
            filename = backup_config(dev)
            if filename is None:
                result = "[" + dev["name"] + "] 备份失败，请查看终端输出"
            else:
                result = "[" + dev["name"] + "] 已备份到 " + filename
        elif action == "compare":
            files = sorted(glob.glob("backup_" + dev["name"] + "_*.txt"))
            if len(files) < 2:
                result = dev["name"] + " 的备份只有 " + str(len(files)) + " 份，至少需要 2 份才能对比"
            else:
                result = "对比：" + files[-2] + "  ->  " + files[-1]
                diff_text = get_diff_text(files[-2], files[-1])

    rows = ""
    if devices:
        for dev in devices:
            cls = "ok" if dev["status"] == "在线" else "off"
            rows += ("<tr><td><b>" + html_lib.escape(dev["name"]) + "</b></td>"
                     "<td class='ip'>" + html_lib.escape(dev["ip"]) + "</td>"
                     "<td><span class='badge " + cls + "'>" +
                     html_lib.escape(dev["status"]) + "</span></td></tr>")
    else:
        rows = "<tr><td colspan='3' style='color:#9ca3af'>设备清单为空，请检查 devices.txt</td></tr>"

    options = ""
    for dev in devices:
        options += ("<option value='" + dev["name"] + "'>" +
                    dev["name"] + "  " + dev["ip"] + "</option>")

    page = "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='UTF-8'>"
    page += "<title>网络设备配置管理系统</title><style>" + CSS + "</style></head><body>"
    page += "<div class='wrap'>"
    page += "<h1>网络设备配置管理系统</h1>"
    page += "<div class='sub'>基于 Flask + Netmiko 的批量配置下发、备份与变更追踪</div>"

    page += "<div class='card'><h2>设备台账</h2>"
    page += ("<table><thead><tr><th>设备名称</th><th>IP 地址</th><th>状态</th></tr></thead>"
             "<tbody>" + rows + "</tbody></table></div>")

    page += "<div class='card'><h2>操作</h2>"
    page += "<form method='post' class='form'>"
    page += "<div class='field'><label>目标设备</label><select name='device'>" + options + "</select></div>"
    page += "<div class='field'><label>VLAN ID</label><input type='text' name='vlan_id' size='6' placeholder='如 300'></div>"
    page += "<div class='field'><label>名称</label><input type='text' name='vlan_name' size='12' placeholder='可选'></div>"
    page += "<button class='primary' name='action' value='deploy'>下发 VLAN</button>"
    page += "<button name='action' value='backup'>备份配置</button>"
    page += "<button name='action' value='compare'>对比最新两份备份</button>"
    page += "</form></div>"

    if result:
        level = "bad" if any(w in result for w in BAD_WORDS) else "ok"
        page += "<div class='card'><h2>结果</h2>"
        page += "<div class='alert " + level + "'>" + html_lib.escape(result) + "</div>"
        if diff_text:
            page += "<h2 style='margin-top:20px'>配置差异</h2>"
            page += "<pre class='diff'>" + colorize(diff_text) + "</pre>"
        page += "</div>"

    page += "<div class='foot'>网络工程毕业设计 · 2027 届</div>"
    page += "</div></body></html>"
    return page


app.run(debug=True, use_reloader=False)
