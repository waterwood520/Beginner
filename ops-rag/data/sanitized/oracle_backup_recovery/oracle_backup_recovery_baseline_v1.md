# Oracle 备份恢复基线知识库 v1

## 1. 文档定位

这份文档由原始学习清单中的 Oracle 安装、基础检查、RMAN 与恢复相关内容重构而来。

本版保留：

- Oracle 环境变量与实例识别
- 数据库状态与核心目录检查
- 归档模式与强制日志
- RMAN 备份恢复基础
- 恢复目录的正确定位

本版移除：

- 真实密码
- 真实主机信息
- 原始飞书深链
- 重复安装细节
- 过于具体的实验环境参数

## 2. 先纠正几个关键概念

### 2.1 ORACLE_SID 不是数据库名本身

`ORACLE_SID` 表示实例标识，常常和数据库名相同，但概念上不是一回事。

对单实例环境，常见情况是：

- `ORACLE_SID = orcl`
- `DB_NAME = orcl`

但在 Data Guard 或其他场景下：

- `DB_NAME` 可能相同
- `DB_UNIQUE_NAME` 不同
- `ORACLE_SID` 也可能不同

### 2.2 恢复目录不是第一版必需项

Recovery Catalog 是可选能力，不是最小版恢复链路的必需前提。

第一版知识库里，应把它写成：

- `可选`
- `适合需要集中管理备份元数据的场景`

### 2.3 不保留硬编码密码

原始笔记中的密码示例全部改成占位符：

- `<sys_password>`
- `<system_password>`
- `<catalog_password>`

## 3. Oracle 基线检查

### 3.1 环境变量

最小检查：

```bash
echo $ORACLE_HOME
echo $ORACLE_SID
env | grep ORACLE
```

### 3.2 连接数据库并确认实例状态

```sql
sqlplus / as sysdba
select instance_name, status from v$instance;
select open_mode from v$database;
show user;
```

### 3.3 查看核心文件位置

```sql
show parameter spfile;
show parameter control_files;
select file_name from dba_data_files;
show parameter db_recovery_file_dest;
```

这些信息适合做知识库问答，因为它们直接服务于：

- 确认实例状态
- 找数据文件
- 找控制文件
- 找恢复相关目录

## 4. 归档模式与强制日志

### 4.1 归档模式检查

```sql
archive log list;
select log_mode from v$database;
```

### 4.2 如需开启归档

```sql
shutdown immediate;
startup mount;
alter database archivelog;
alter database open;
```

### 4.3 强制日志检查

```sql
select force_logging from v$database;
```

### 4.4 如需开启强制日志

```sql
alter database force logging;
```

说明：

- 开启 `force logging` 不等于已经满足 Data Guard 前提
- Data Guard 场景仍应确保数据库处于 `ARCHIVELOG` 模式

## 5. RMAN 基础能力

### 5.1 第一版知识库应该回答哪些问题

- 如何确认数据库是否适合做在线备份
- 如何确认归档模式
- 如何确认数据文件和控制文件路径
- RMAN 恢复时至少需要哪些关键文件/元数据
- 异机恢复与恢复目录是否必须

### 5.2 RMAN 最小连接方式

```bash
rman target /
```

### 5.3 恢复目录连接是可选的

如果使用恢复目录，才会出现：

```bash
rman catalog <catalog_user>/<catalog_password>@<catalog_db> target /
```

但第一版项目里，不建议把恢复目录写成默认必须项。

## 6. Recovery Catalog 的正确定位

原始资料里包含恢复目录的创建步骤，但知识库中要注明：

- Recovery Catalog 是可选组件
- 更推荐单独的 catalog 数据库或专门管理实例
- 不建议把“演示环境里的 catalog 做法”直接当成通用最佳实践

因此在第一版知识库里，对恢复目录的表达应该是：

### 建议说法

- 如果需要跨多数据库统一管理备份元数据，可以使用 Recovery Catalog
- 若只做单库或最小演示，可先不引入 Recovery Catalog

## 7. 密码文件与安全表达

原始资料里有密码文件操作，这类内容可以保留，但必须脱敏。

示例表达：

```bash
orapwd file=$ORACLE_HOME/dbs/orapw<sid> password=<sys_password> entries=20 force=y
```

不要保留：

- 真实实例名
- 真实密码
- 真实 scp 目标地址

## 8. 第一版应保留的恢复知识块

适合进入知识库的内容：

- 实例与数据库状态检查
- 核心文件位置定位
- 归档模式开启与验证
- 强制日志开启与验证
- RMAN 基本连接方式
- 恢复目录的作用与可选性

暂不建议进入第一版的内容：

- 特定客户目录结构
- 特定环境密码
- 大量实验环境输出截图
- 单次演示用的临时路径

## 9. 第一版建议的问答方向

- ORACLE_SID、DB_NAME、DB_UNIQUE_NAME 有什么区别
- 如何确认数据库当前是否处于归档模式
- 如何开启 ARCHIVELOG
- 如何查看控制文件和数据文件位置
- RMAN 恢复目录是不是必须
- 恢复前至少要确认哪些基础信息

## 10. 官方参考

- Oracle Database Instance
  https://docs.oracle.com/en/database/oracle/oracle-database/12.2/cncpt/oracle-database-instance.html
- ORACLE_SID 说明
  https://docs.oracle.com/en/database/oracle/oracle-database/19/ntqrf/oracle-sid.html
- Selecting a Database Name
  https://docs.oracle.com/en/database/oracle/oracle-database/12.2/rilin/selecting-a-database-name.html
- Oracle Database Backup and Recovery User's Guide 19c
  https://docs.oracle.com/en/database/oracle/oracle-database/19/bradv/index.html
- Duplicating Databases
  https://docs.oracle.com/en/database/oracle/oracle-database/19/bradv/rman-duplicating-databases.html
