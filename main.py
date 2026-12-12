"""命令行入口

用法：
    python main.py                         显示台账 + 连接测试
    python main.py --deploy 300 test300    批量下发 VLAN
    python main.py --backup                批量备份配置
    python main.py --test                  仅做连接测试
"""

import argparse

from netdev import (load_devices, show_all, count_online, test_all,
                    deploy_vlan_batch, backup_config)


def main():
    parser = argparse.ArgumentParser(description="网络设备配置管理（命令行）")
    parser.add_argument("--deploy", nargs=2, metavar=("VLAN_ID", "NAME"),
                        help="批量下发 VLAN，例如 --deploy 300 test300")
    parser.add_argument("--backup", action="store_true", help="批量备份在线设备配置")
    parser.add_argument("--test", action="store_true", help="仅做连接测试")
    args = parser.parse_args()

    devices = load_devices("devices.txt")
    show_all(devices)
    print(f"共 {len(devices)} 台设备，其中 {count_online(devices)} 台在线")

    if args.deploy:
        vlan_id, vlan_name = args.deploy
        ok, failed, cost = deploy_vlan_batch(devices, vlan_id, vlan_name)
        print(f"\n批量下发完成：成功 {ok} 台，失败 {failed} 台，耗时 {cost:.1f} 秒")

    elif args.backup:
        print("\n==== 批量备份 ====")
        for dev in devices:
            if dev["status"] == "在线":
                backup_config(dev)

    else:
        test_all(devices)


if __name__ == "__main__":
    main()
