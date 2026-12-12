import os
import sys
sys.path.append(r"D:/Lib/site-packages")

import difflib
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from netmiko import ConnectHandler

# ---- 连接参数（密码可走环境变量，代码里只留默认值兜底）----
DEVICE_TYPE = "huawei_telnet"
DEFAULT_TIMEOUT = 10
MAX_WORKERS = 8

USERNAME = os.getenv("NETDEV_USER", "admin")
PASSWORD = os.getenv("NETDEV_PASS", "Admin@123")


def connect(dev, timeout=DEFAULT_TIMEOUT):
    """建立一次设备连接。失败时抛异常，由调用方处理。"""
    return ConnectHandler(
        device_type=DEVICE_TYPE,
        host=dev["ip"],
        username=USERNAME,
        password=PASSWORD,
        timeout=timeout,
    )


# ---- 台账 ----
def parse_line(line):
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 4:
        raise ValueError("设备行格式应为 name,ip,status,model，实际为：" + line)
    return {"name": parts[0], "ip": parts[1], "status": parts[2], "model": parts[3]}


def get_status_text(dev):
    if dev["status"] == "在线":
        return "OK"
    else:
        return "NG"


def show_all(devices):
    print("======= 设备台账 =======")
    for dev in devices:
        mark = get_status_text(dev)
        print(f"{dev['name']:<6}{dev['ip']:<18}{dev['model']:<8}{dev['status']:<6}{mark}")
    print("-" * 46)


def count_online(devices):
    count = 0
    for dev in devices:
        if dev["status"] == "在线":
            count = count + 1
    return count


def load_devices(filename):
    devices = []
    try:
        with open(filename, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line == "":
                    continue
                devices.append(parse_line(line))
    except FileNotFoundError:
        print(f"警告：找不到文件 {filename}，返回空列表")
    return devices


# ---- 连接测试 ----
def connect_devices(dev):
    try:
        conn = connect(dev, timeout=5)
        version = conn.send_command("display version")
        conn.disconnect()
        return version
    except Exception as e:
        print("   [原因]", type(e).__name__)
        return None


def test_all(devices):
    print("==== 连接测试 ====")
    for dev in devices:
        version = connect_devices(dev)
        if version is None:
            print(f"{dev['name']} ({dev['ip']}) -> 连接失败")
        else:
            print(f"{dev['name']} ({dev['ip']}) -> 连接成功")


# ---- 配置下发 ----
def _vlan_exists(conn, vlan_id):
    """回读设备，判断 VLAN 是否真的存在。"""
    out = conn.send_command("display vlan " + str(vlan_id))
    if "Error" in out or "does not exist" in out:
        return False
    return str(vlan_id) in out


def deploy_vlan(dev, vlan_id, vlan_name):
    """下发 VLAN，并回读设备确认真实生效。生效返回 True。

    注意：send_config_set 返回成功只代表命令发出去了，
    不代表设备真的创建了 VLAN。所以必须回读一次。
    """
    try:
        conn = connect(dev)
        commands = ["vlan " + str(vlan_id)]
        if vlan_name:
            commands.append("description " + vlan_name)
        conn.send_config_set(commands)

        ok = _vlan_exists(conn, vlan_id)
        conn.disconnect()

        if ok:
            print("[" + dev["name"] + "] 下发并回读验证成功：VLAN " + str(vlan_id))
        else:
            print("[" + dev["name"] + "] 命令已发送，但回读未发现 VLAN " + str(vlan_id))
        return ok
    except Exception as e:
        print("[" + dev["name"] + "] 下发失败：", type(e).__name__)
        return False


def deploy_vlan_batch(devices, vlan_id, vlan_name, max_workers=MAX_WORKERS):
    """并发批量下发。返回 (成功台数, 失败台数, 耗时秒)。

    用线程池限制并发数，避免同时连太多设备把设备或本机打挂。
    """
    online = [d for d in devices if d["status"] == "在线"]
    offline = len(devices) - len(online)

    start = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(deploy_vlan, d, vlan_id, vlan_name) for d in online]
        for fut in as_completed(futures):
            try:
                results.append(fut.result())
            except Exception:
                results.append(False)
    elapsed = time.time() - start

    ok = sum(1 for r in results if r)
    failed = len(results) - ok + offline
    return ok, failed, elapsed


def deploy_vlan_serial(devices, vlan_id, vlan_name):
    """串行批量下发，用来和并发版本对比耗时。"""
    online = [d for d in devices if d["status"] == "在线"]
    offline = len(devices) - len(online)

    start = time.time()
    ok = 0
    for d in online:
        if deploy_vlan(d, vlan_id, vlan_name):
            ok += 1
    elapsed = time.time() - start

    return ok, len(online) - ok + offline, elapsed


# ---- 配置备份 ----
def backup_config(dev):
    try:
        conn = connect(dev)
        config = conn.send_command("display current-configuration")
        conn.disconnect()

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = "backup_" + dev["name"] + "_" + stamp + ".txt"

        with open(filename, "w", encoding="utf-8") as f:
            f.write(config)

        print("已备份到", filename)
        return filename
    except Exception as e:
        print("备份失败：", type(e).__name__)
        return None


# ---- 配置对比 ----
def compare_backup(file1, file2):
    print(get_diff_text(file1, file2))


def get_diff_text(file1, file2):
    with open(file1, "r", encoding="utf-8") as f:
        old = f.readlines()

    with open(file2, "r", encoding="utf-8") as f:
        new = f.readlines()

    d = difflib.Differ()
    lines = []
    for line in d.compare(old, new):
        if line.startswith("+ ") or line.startswith("- "):
            lines.append(line.rstrip())

    if len(lines) == 0:
        return "两份配置完全相同"

    return "\n".join(lines) + "\n共 " + str(len(lines)) + " 处差异"
