# 网络设备配置自动化管理系统

一套面向华为交换机的批量配置管理工具。通过 Web 界面或命令行完成设备台账管理、
VLAN 批量下发、配置备份与变更对比。

## 为什么做这个

园区网设备的日常运维有两个痛点：

1. **手工配置效率低** —— 几十台设备逐台登录敲命令，重复且易错
2. **变更难追溯** —— 出问题后无法回答"昨晚这台设备是不是被人改过"

这个项目把这两件事变成"网页上点一下"。

## 功能

| 功能 | 说明 |
|---|---|
| 设备台账 | 从 `devices.txt` 加载，增删设备不改代码 |
| 连通性测试 | 逐台验证可达性，区分成功与失败 |
| **VLAN 并发下发** | 线程池批量下发，下发后回读设备验证 |
| 配置备份 | 抓取当前配置，按时间戳存档 |
| 配置对比 | difflib 逐行比对，定位新增与删除的行 |

## 技术栈

Python 3.10+ / Flask / Netmiko / difflib / ThreadPoolExecutor

## 架构

```
devices.txt ──> load_devices() ──> [设备字典列表]
                                        |
              +-------------------------+-------------------------+
              |                         |                         |
              v                         v                         v
        test_all()            deploy_vlan_batch()          backup_config()
              |                         |                         |
              +------------ Netmiko（Telnet）-------------------+
                                        |
                        +---------------+---------------+
                        |                               |
                        v                               v
              display vlan <id>              display current-configuration
              （回读验证，读到才算成功）        （写入带时间戳的备份文件）
                                                          |
                                                  get_diff_text()
                                                （两份备份逐行比对）
```

## 快速开始

### 1. 环境

- Python 3.10 及以上
- 华为 eNSP 模拟器（或真实 VRP 设备）

### 2. 安装依赖

```
pip install -r requirements.txt
```

### 3. 准备设备清单

编辑 `devices.txt`，每行一台设备，逗号分隔：

```
名称,IP,状态,型号
SW1,192.168.56.254,在线,S5700
R1,192.168.1.1,离线,S3700
```

### 4. 配置账号

账号密码在 `netdev.py` 顶部，也可以用环境变量覆盖：

```
set NETDEV_USER=admin
set NETDEV_PASS=your_password
```

> 代码中的默认密码仅用于本地 eNSP 实验环境。
> 生产环境请使用环境变量，不要把真实密码提交到仓库。

### 5. 启动

```
python web.py
```

浏览器打开 http://127.0.0.1:5000

## 并发设计

批量下发用 `ThreadPoolExecutor` 实现，默认 8 并发。

`benchmark.py` 实测（20 台设备，单台模拟连接耗时 1 秒）：

| 模式 | 耗时 | 加速 |
|---|---|---|
| 串行 | 20.0 秒 | 基准 |
| 并发 4 线程 | 5.0 秒 | 4.0x |
| **并发 8 线程** | **3.0 秒** | **6.7x** |
| 并发 16 线程 | 2.0 秒 | 10.0x |

**为什么默认 8 而不是 16：** 交换机侧存在并发连接数限制，同时压太多会被拒绝连接。
8 是速度与稳定性的折中。

> 说明：以上为模拟延迟基准，验证的是并发机制本身。
> 真实多设备环境的并发上限需要通过实际压测确定。

## 项目结构

```
netdev.py           核心函数库（连接、下发、备份、对比）
web.py              Web 入口
main.py             命令行入口
benchmark.py        并发基准测试
devices.txt         设备清单
requirements.txt    依赖清单
```

## 开发中遇到的问题

### 1. SSH 连不上：paramiko 5.x 与老版本 VRP 不兼容

**现象**：`Incompatible ssh peer (no acceptable kex algorithm)`

**排查**：`paramiko.Transport._kex_info` 中只剩 8 个算法，没有任何 sha1 实现；
而 eNSP 的 VRP 5.110 只支持 sha1 系列（group1-sha1 等）。两端零交集。

**结论**：改用 Telnet（`device_type = "huawei_telnet"`）。

### 2. telnet server enable 与 stelnet server enable 是两条不同命令

`stelnet` 是 SSH（22 端口），`telnet` 是明文 telnet（23 端口）。
配置里只有 `stelnet server enable` 时，22 端口开着但 23 端口不通。

### 3. display current-configuration 输出会被分页截断

VRP 输出超过一屏会暂停并显示 `---- More ----`。
裸 socket 抓取只能拿到第一屏，且不会报错。
Netmiko 的 `send_command()` 会自动处理翻页。

### 4. eNSP 的 save 必须手动输入文件名

提示 `Please input the file name [vrpcfg.zip]:` 时直接回车，配置不会保存。

### 5. 程序报成功不等于设备上生效

`send_config_set()` 返回不代表配置已应用。
本项目在下发后会执行 `display vlan <id>` 回读设备，只有读到该 VLAN 才返回成功。

### 6. 设备刚启动时 telnet 服务尚未就绪

设备启动后立即测 23 端口会失败，几秒后才可连接。
测端口失败应先重试一次再判断。

## 已知限制

- 单机原型，未实现用户权限与操作审计
- 配置以文件形式存储，未入库
- 下发失败未做自动重试
- 目前仅在华为 VRP 上验证过
