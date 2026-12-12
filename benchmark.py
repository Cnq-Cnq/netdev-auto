"""并发下发基准测试

用模拟的网络延迟，对比不同并发度下的总耗时。
不需要真实设备，用来验证并发机制的实际加速效果。

运行：D:\\python.exe benchmark.py
"""

import sys
sys.path.append(r"D:/Lib/site-packages")

import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def fake_deploy(dev, delay):
    """模拟一次「连接 → 下发 → 回读验证」的总耗时。"""
    time.sleep(delay)
    return True


def run_serial(devices, delay):
    start = time.time()
    for d in devices:
        fake_deploy(d, delay)
    return time.time() - start


def run_concurrent(devices, delay, workers):
    start = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fake_deploy, d, delay) for d in devices]
        for f in as_completed(futures):
            f.result()
    return time.time() - start


if __name__ == "__main__":
    N = 20
    DELAY = 1.0
    devices = [{"name": "SW" + str(i)} for i in range(1, N + 1)]

    print("=" * 54)
    print("并发下发基准测试")
    print("设备数 %d ｜ 单台模拟耗时 %.1f 秒" % (N, DELAY))
    print("=" * 54)

    s = run_serial(devices, DELAY)
    print("串行            %6.1f 秒    ← 基准" % s)

    for w in (4, 8, 16):
        c = run_concurrent(devices, DELAY, w)
        print("并发 %2d 线程    %6.1f 秒    加速 %.1f 倍" % (w, c, s / c))

    print("=" * 54)
    print("说明：并发数不是越大越好。设备侧有连接数限制，")
    print("      实际部署取 8 左右，兼顾速度和稳定性。")
