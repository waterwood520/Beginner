# Linux 运维基线知识库 v1

## 1. 文档定位

这份文档由原始学习笔记整理而来，已经做过结构重组与脱敏，适合作为第一版运维 RAG 的 Linux 数据源。

本版只保留：

- 版本识别
- 网络与主机名
- 防火墙与服务管理
- 日志排查
- 时间同步
- 本地仓库与基础依赖
- 存储与 LVM 基础检查

本版刻意移除：

- 飞书图片链接
- 真实 IP / 主机名 / UUID
- 产品专属端口与客户场景
- 重复示例和过细的安装截图说明

## 2. 版本与工具边界

在 Linux 运维资料里，很多命令是否适用，取决于系统版本。

### 2.1 老版本系统

常见如：

- CentOS 7
- RHEL 7
- 部分旧版 openEuler

这类系统常见：

- `ifcfg-*` 网卡配置文件
- `network` 服务
- `iptables-services`

### 2.2 新版本系统

常见如：

- RHEL 8/9
- Oracle Linux 8/9
- 较新 openEuler

这类系统更推荐：

- `NetworkManager`
- `nmcli`
- `firewalld`
- `systemd-journald`
- `chronyd`

因此，第一版知识库不要把某一套命令当成“全系统通用答案”。

## 3. 主机基线检查

最小检查顺序建议固定为：

```bash
cat /etc/os-release
hostnamectl
ip a
lsblk
df -h
free -h
systemctl --failed
```

建议理解为：

- 先看版本
- 再看主机标识
- 再看网络
- 再看磁盘
- 再看内存
- 最后看失败服务

## 4. 网络配置基线

### 4.1 先检查，不要直接改

```bash
ip a
ip route
nmcli connection show
```

### 4.2 老系统常见做法

对于使用 `ifcfg-*` 的系统，可以检查：

```bash
ls /etc/sysconfig/network-scripts/
cat /etc/sysconfig/network-scripts/ifcfg-<网卡名>
```

典型静态 IPv4 参数包括：

- `BOOTPROTO=static`
- `ONBOOT=yes`
- `IPADDR=<示例地址>`
- `PREFIX=<示例前缀>`
- `GATEWAY=<示例网关>`

说明：

- 这里的 `<示例地址>` 和 `<示例网关>` 必须使用脱敏占位值
- 第一版知识库中不保留真实地址

### 4.3 新系统推荐做法

对 RHEL / Oracle Linux 新版本，更推荐 `nmcli`：

```bash
nmcli connection show
nmcli connection edit <连接名>
```

可调整项通常包括：

- `ipv4.method`
- `ipv4.addresses`
- `ipv4.gateway`
- `connection.autoconnect`

### 4.4 网络改完后的最小验证

```bash
ip a
ip route
ping -c 4 <网关占位符>
```

如果是远程机器，改 IP 前要先确认：

- 当前连接方式
- 回退方案
- 是否会导致 SSH 断连

## 5. 主机名管理

查看主机名：

```bash
hostname
hostnamectl
```

修改主机名：

```bash
hostnamectl set-hostname <host-a>
```

建议：

- 第一版知识库只保留占位主机名
- 不保留真实业务主机名

## 6. 防火墙与端口管理

### 6.1 校正后的建议

原始笔记里同时出现了 `firewalld` 和 `iptables` 做法，这在实际环境里是常见的，但知识库里需要讲清楚边界：

- 现代 RHEL / Oracle Linux 环境，优先使用 `firewalld`
- 只有在明确安装了 `iptables-services` 或历史环境要求时，才使用 `iptables`

### 6.2 firewalld 常见检查

```bash
systemctl status firewalld
firewall-cmd --list-all
firewall-cmd --list-services
```

### 6.3 开放端口的推荐表达

不要写死业务端口背景，知识库里统一写成模板：

```bash
firewall-cmd --permanent --add-port=<port>/tcp
firewall-cmd --reload
firewall-cmd --list-ports
```

### 6.4 iptables 注意点

如果环境里确实使用 `iptables`，至少要说明：

- 规则是否只改运行时
- 是否已经持久化
- 服务是否存在

因此知识库里只保留概念说明，不鼓励把 `iptables -I ...` 当成默认推荐答案。

## 7. 服务与日志排查

这部分是第一版最值得保留的 Linux 数据。

### 7.1 先看服务状态

```bash
systemctl status <service>
systemctl --failed
```

### 7.2 再看日志

```bash
journalctl -u <service> -b
journalctl -xe
tail -n 200 /var/log/messages
```

### 7.3 网络与端口检查

```bash
ss -ntlp
ss -an
```

### 7.4 资源层检查

```bash
top
ps -ef
free -h
df -h
```

日志排查的推荐顺序：

1. `systemctl status`
2. `journalctl`
3. 端口与进程
4. 资源状态

## 8. 时间同步

原始笔记里有 `ntpdate` 做法，但对较新的 RHEL / Oracle Linux 版本，不应把它作为默认答案。

更推荐保留：

```bash
timedatectl
systemctl status chronyd
chronyc sources -v
chronyc tracking
hwclock --show
```

如果只是修正时区：

```bash
timedatectl set-timezone Asia/Shanghai
```

如果需要把系统时间写回硬件时钟：

```bash
hwclock --systohc
```

## 9. 本地仓库与依赖安装

原始资料里关于本地 yum 源的经验有保留价值，但不需要把镜像分卷上传细节全部纳入第一版知识库。

第一版只保留最小流程：

1. 识别系统版本
2. 准备匹配版本的软件源介质
3. 挂载到本地目录
4. 配置 repo 文件
5. 用 `yum repolist` 或 `dnf repolist` 验证

验证命令：

```bash
cat /etc/os-release
mount | grep -i iso
yum repolist
dnf repolist
```

## 10. 存储与 LVM 基线

原始学习清单里有大量扩容步骤，但第一版知识库不应直接塞入非常具体的“某一次扩容操作”。

更适合作为第一版知识库的是：

### 10.1 先识别当前磁盘与卷

```bash
lsblk
blkid
df -h
pvs
vgs
lvs
```

### 10.2 关注 3 个问题

- 是普通分区还是 LVM
- 文件系统是 `xfs` 还是 `ext4`
- 是扩现有卷还是新增挂载点

### 10.3 扩容结论模板

知识库回答时应优先给出：

1. 当前磁盘/卷/文件系统类型
2. 风险提示
3. 推荐操作路径

而不是一上来直接给破坏性命令。

## 11. 第一版建议纳入知识库的问答主题

- 如何识别 Linux 版本和核心系统状态
- 新旧系统上静态 IP 的常见配置方式
- firewalld 与 iptables 的区别和使用边界
- 服务启动失败时的标准排查顺序
- 如何使用 journalctl 与 systemctl 排查服务问题
- 如何检查时间同步状态
- 如何识别当前磁盘是否使用了 LVM

## 12. 官方参考

- Oracle Linux 9 systemd
  https://docs.oracle.com/en/operating-systems/oracle-linux/9/systemd/
- RHEL 9 日志排障
  https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_basic_system_settings/assembly_troubleshooting-problems-using-log-files_configuring-basic-system-settings
- RHEL 9 时间同步
  https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_basic_system_settings/configuring-time-synchronization_configuring-basic-system-settings
- RHEL 9 网络配置
  https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_and_managing_networking/index
- RHEL 9 firewalld
  https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_firewalls_and_packet_filters/index
- journalctl man page
  https://www.man7.org/linux/man-pages/man1/journalctl.1.html
- systemctl man page
  https://man7.org/linux/man-pages/man1/systemctl.1.html
- ss man page
  https://www.man7.org/linux/man-pages/man8/ss.8.html
