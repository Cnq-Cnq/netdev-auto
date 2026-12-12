from netdev import backup_config

dev = {"name": "SW1", "ip": "192.168.56.254", "status": "在线"}
result = backup_config(dev)

if result is None:
    print("备份失败")
else:
    print("成功，文件名：", result)
