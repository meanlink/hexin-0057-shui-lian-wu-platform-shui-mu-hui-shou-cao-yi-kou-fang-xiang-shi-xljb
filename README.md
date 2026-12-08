# 水帘 · 舞台水幕回收槽溢口方向试验

微澜舞美班的四名道具师在离线模型上试验回收槽。手写点阵未取样的边角常被漏判，挡片挪过后只盯目标格，旁边滴量超标也可能被签走。后端按稀疏滴量插值，保存挡片换位和邻格复查结果，供道具交接。所有数据与阈值为模拟场景。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl -fsS http://127.0.0.1:18486/health
curl -fsS http://127.0.0.1:18486/openapi.json
```

网关、后端、PostgreSQL 使用 18486、19486、17986。Worker 后台求解，Redis 保存心跳，环境文件控制端口、口令、JWT 和 seed。backend/domain 保存业务，backend/migrations 保存实体关系。宿主直启需配置 DATABASE_URL、REDIS_URL、JWT_SECRET、PROJECT_ID，启动 uvicorn main:app 和 python -m core.queue_worker。重复 seed 安装同一模型架及原始滴量。许可见 LICENSE。

| 账号 | 密码 | 工作 |
|---|---|---|
| admin | admin-hexin-demo | 初始化吸水格并签发试验设置 |
| operator | operator-hexin-demo | 原始测量、估算、换片与复验 |
| viewer | viewer-hexin-demo | 查估算图和复验单 |

POST /auth/login 获取 Bearer 凭证。渠片方向位于 domain/field.py 与迁移 010，报告与封存见迁移 020，复勘和签审阶段见 domain/rechecks.py 与迁移 030。

## 剧本

1. 15:00 从 GET /basins/TRAY-EAST 查九格吸水片，读取 GET /trials/SPLASH-09/samples 核对七格原始值，C21 有 7.1 mL。
2. 15:05 POST /trials/SPLASH-09/surface 排普通克里金任务，查询 GET /jobs/{id}，预测 C22 高于 C11。原始测量形成冻结快照。
3. 15:15 POST /trials/SPLASH-09/baffles 填 ref、aim_cell，挡片换位只准选模型显示的主要未测溢口。GET /baffles/{ref} 列 C12、C21、C22 三个实测格。
4. 15:20 POST /baffles/{ref}/rechecks 提交 note 和 readings，每项有 cell_code 与 ml。目标 C22 只有 1.4 mL 仍不够签批，因为邻格 C12 有 3.8 mL 超旁格限。
5. 15:30 微调后完整重测，C12、C21、C22 分别为 1、2、1 mL，进入待签。
6. 15:40 管理员 POST /baffles/{ref}/release，两轮格量及签发人供收场班查看。

## 空间模型

使用单位方差指数协方差 exp(−d / 1.4) 和 0.04 块金项。普通克里金的增广方程将权重和约束至 1，从已测五点以上得到未测格估计与方差。选择未测格预计滴量最大者，按曼哈顿侧邻接确定必要复核格。目标准线 2 mL，侧邻准线 3.5 mL。模型与实测职责分别保留。
