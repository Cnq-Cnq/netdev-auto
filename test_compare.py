from netdev import deploy_vlan, backup_config, compare_backup

dev = {"name": "SW1", "ip": "192.168.56.254", "status": "在线"}

print("=== 1. 加 VLAN 300 ===")
deploy_vlan(dev, 300, "test300")

print("")
print("=== 2. 重新备份 ===")
file2 = backup_config(dev)

print("")
print("=== 3. 对比两份配置 ===")
if file2 is None:
    print("备份失败，无法对比")
else:
    compare_backup("backup_SW1_20261106_215205.txt", file2)
