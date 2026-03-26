# Oracle Data Guard 基线知识库 v1

## 1. 文档定位

这份文档从原始学习清单中抽取并整理出适合第一版知识库的 Data Guard 内容。

保留重点：

- 前置条件
- 关键参数
- 网络与密码文件
- 物理备库创建思路
- Redo Apply 启停与验证
- Broker 的定位

移除内容：

- 真实 IP、主机名、实例名
- 真实 listener / tnsnames 明细
- 飞书链接
- 实验环境中的固定密码

## 2. Data Guard 的最小前提

第一版知识库里，必须先把下面几个前提讲清楚：

1. 主库与备库的 `DB_NAME` 一致
2. 主库与备库的 `DB_UNIQUE_NAME` 不同
3. 主库需要启用 `ARCHIVELOG`
4. 主库建议启用 `FORCE LOGGING`
5. Oracle Net 连接必须可用
6. 密码文件与远程认证配置要匹配

## 3. 需要纠正的关键点

### 3.1 仅有 FORCE LOGGING 不够

原始资料中出现了 `FORCE_LOGGING=YES` 但 `LOG_MODE=NOARCHIVELOG` 的例子。

这不能作为 Data Guard 就绪状态的最终判断。

对 Data Guard 来说，主库至少还需要：

- 处于 `ARCHIVELOG`
- 自动归档可用

### 3.2 Broker 不是第一步必需

`DGMGRL / Broker` 很有用，但不是第一版最小链路的前置条件。

更合理的知识顺序是：

1. 先让主备同步成功
2. 再考虑 Broker 管理

### 3.3 监控视图要用新推荐方式

如果资料里使用 `V$MANAGED_STANDBY`，应补充说明：

- 该视图从 12.2 起已被弃用
- Oracle 推荐使用 `V$DATAGUARD_PROCESS`

## 4. 主库前置检查

### 4.1 检查归档与强制日志

```sql
select name, log_mode, force_logging from v$database;
archive log list;
```

### 4.2 检查唯一名与角色

```sql
show parameter db_unique_name;
select database_role, open_mode from v$database;
```

### 4.3 推荐保留的核心参数概念

- `DB_UNIQUE_NAME`
- `LOG_ARCHIVE_CONFIG`
- `LOG_ARCHIVE_DEST_n`
- `FAL_SERVER`
- `STANDBY_FILE_MANAGEMENT`
- `REMOTE_LOGIN_PASSWORDFILE`

知识库里优先讲“参数作用”，而不是只贴一大段参数文件。

## 5. Standby Redo Log 的规则

原始资料里提到“备库日志组数 = 主库日志组数 + 1”的经验，这个方向是对的，但在知识库里应写得更准确：

- 对每个 thread，standby redo log group 数量至少应比 online redo log group 多 1 组

这类内容非常适合作为知识库问答点，因为面试与运维实操里都常见。

## 6. Oracle Net 与密码文件

### 6.1 listener / tnsnames 的表达方式

知识库里只保留占位模板，不保留真实地址：

```text
主库服务名：<primary_service>
备库服务名：<standby_service>
主库地址：<primary_host>
备库地址：<standby_host>
端口：1521
```

### 6.2 密码文件表达方式

```bash
orapwd file=$ORACLE_HOME/dbs/orapw<sid> password=<sys_password> entries=20 force=y
```

说明：

- 初始搭建时密码文件是关键前提之一
- 知识库里不要保留真实密码和真实 scp 目标地址

## 7. 创建物理备库的推荐表达

对于第一版知识库，建议把“创建物理备库”的方法表达为两类：

### 方法 A：基于备份创建

适合：

- 已有备份
- 网络受限
- 希望手工可控

### 方法 B：使用 RMAN DUPLICATE FOR STANDBY

适合：

- 环境互通
- 想减少手工复制步骤

知识库里可保留：

```text
RMAN 提供 DUPLICATE DATABASE ... FOR STANDBY，用于创建备库。
Recovery Catalog 可选，不是必须。
```

## 8. Redo Apply 的启停与验证

### 8.1 启动日志应用

常见形式：

```sql
alter database recover managed standby database disconnect;
```

### 8.2 停止日志应用

```sql
alter database recover managed standby database cancel;
```

### 8.3 验证同步状态

推荐优先查看：

```sql
select database_role, open_mode from v$database;
select name, value from v$dataguard_stats where name in ('transport lag','apply lag');
select * from v$dataguard_process;
```

### 8.4 关于只读打开

如果物理备库以只读方式打开并同时应用日志，这属于 Active Data Guard 场景。

第一版知识库只需要知道：

- 只读打开和 Redo Apply 的组合有版本与许可边界
- 不要把所有“只读 + apply”场景都当成默认配置

## 9. Broker 的定位

Broker 可以简化：

- 配置管理
- 状态查看
- 切换和故障转移

但对第一版最小项目而言：

- Broker 是增强项
- 不是必需项

因此第一版知识库里，Broker 保留为“进阶主题”更合适。

## 10. 修改主备 IP 的内容如何处理

原始资料中有较长的“Data Guard 环境修改主备 IP”操作记录。

这类内容可以保留，但建议在知识库里只作为：

- 专题维护场景
- 不作为基础搭建流程的一部分

推荐的知识表达方式是：

1. 停止实例与监听
2. 修改系统网络配置
3. 修改 Oracle Net 配置
4. 启动监听与数据库
5. 验证主备同步

不要把某次实验环境的真实地址直接保留。

## 11. 第一版建议的问答方向

- Data Guard 建立前要满足哪些前提
- `DB_NAME` 和 `DB_UNIQUE_NAME` 的区别是什么
- 为什么主库必须开启归档
- `FORCE LOGGING` 与 `ARCHIVELOG` 的关系是什么
- Standby Redo Log 应该如何规划
- Broker 是不是必须
- 如何判断备库是否正在应用日志

## 12. 官方参考

- Creating a Physical Standby Database
  https://docs.oracle.com/en/database/oracle/oracle-database/19/sbydb/creating-oracle-data-guard-physical-standby.html
- Managing Physical and Snapshot Standby Databases
  https://docs.oracle.com/en/database/oracle/oracle-database/19/sbydb/managing-oracle-data-guard-physical-standby-databases.html
- Duplicating Databases
  https://docs.oracle.com/en/database/oracle/oracle-database/19/bradv/rman-duplicating-databases.html
- Deprecated Features in Oracle Database 12c Release 2
  https://docs.oracle.com/en/database/oracle/oracle-database/18/upgrd/deprecated-features-oracle-database-12c-r2.html
