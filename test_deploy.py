from netdev import deploy_vlan

dev = {"name": "SW1", "ip": "192.168.56.254", "status": "在线"}

ok = deploy_vlan(dev, 100, "test_vlan")

if ok:
    print("下发成功")
else:
    print("下发失败")
