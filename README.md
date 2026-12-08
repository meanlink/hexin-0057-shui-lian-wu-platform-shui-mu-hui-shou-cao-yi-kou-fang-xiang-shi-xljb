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

POST /auth/login 获取 Bearer 凭证。渠片方向位于 domain/field.py 与迁移 010，报告与封存见迁移 020，复勘和签审阶段见 domain/rechecks.py 与迁移 030，溢图版本、补测与漂移模型见迁移 040。

## 剧本

1. 15:00 从 GET /basins/TRAY-EAST 查九格吸水片，读取 GET /trials/SPLASH-09/samples 核对七格原始值，C21 有 7.1 mL。
2. 15:05 POST /trials/SPLASH-09/surface 排普通克里金任务，查询 GET /jobs/{id}，预测 C22 高于 C11。原始测量形成冻结快照。
3. 15:15 POST /trials/SPLASH-09/baffles 填 ref、aim_cell，挡片换位只准选模型显示的主要未测溢口，换位单锚定当时的溢图版本。GET /baffles/{ref} 列 C11、C12、C21、C22 四个格（含对角角格 C11）。
4. 15:20 POST /baffles/{ref}/rechecks 提交 note、readings 与可选 idempotency_key，每项有 cell_code 与 ml。目标 C22 只有 1.4 mL 仍不够签批，因为旁格 C12 有 3.8 mL 超旁格限；角格 C11 超标同样拦截。
5. 15:30 微调后完整重测，各格回到限值内，进入待签。同键重试不新增第二张复验单。
6. 15:40 管理员 POST /baffles/{ref}/release，两轮格量及签发人供收场班查看。
7. 16:05 灌水后可 POST /trials/{ref}/supplements 追加补测（不动冻结原始值），再次排 surface 生成新版本溢图；旧图与原签发按原时刻仍可在 GET /trials/{ref}/surface/versions 与 ?version=n 回查。

## 空间模型

使用单位方差指数协方差 exp(−d / 1.4) 和 0.04 块金项。首版溢图用普通克里金：增广方程将权重和约束至 1，从已测五点以上得到未测格估计与方差。校准台沿横轴逐格加大给量时，恒定均值假设会把右端未测格拉向全局均值（实给 2.1 mL 只报约 1.9 mL），中央格却仍对得上。补测后再排的溢图改用线性漂移通用克里金，漂移基函数为 [1, x]，线性给量属于该基函数空间，十二乘十二满盘八十格实测时各未测格与实给相差不超过 0.1 mL，中央格同样达标。选择未测格预计滴量最大者，按切比雪夫距离 1（侧邻加四角）确定必要复核格。目标准线 2 mL，侧邻准线 3.5 mL。模型与实测职责分别保留，溢图按版本留存，复验单按幂等键去重，写入失败不覆盖旧版签发。

## 校准槽示例

TRAY-LINEAR / SPLASH-12 是随 seed 安装的 12×12 校准槽：80 格实测、给量沿横轴逐格线性加大（右列真值 2.1 mL）。首版普通克里金在右端欠报，补测右端格后第二版漂移模型把全部未测格拉回 0.1 mL 公差内；排任务到溢图可读的求解过程在 2 秒以内。
