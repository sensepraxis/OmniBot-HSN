# OmniBot-HSN · 礼行智导

服务机器人人机交互与社交导航系统（**H**uman-robot interaction & **S**ocial **N**avigation）。

面向智慧展厅、高校走廊、政务大厅等场景，将近体学分区、行人意图预测、社交代价地图、通行礼仪仲裁与伴行控制收成一条可演示闭环。当前版本以内置**仿真地图 + 仿真行人**开箱演示，零硬件依赖。默认地图为智慧展厅一层（20 m × 12 m，栅格 0.25 m）。

> **无需登录。** 打开浏览器即可使用产品落地页与社交导航工作台。

口号：社交感知 · 礼仪通行 · 伴行领航。

---

## 功能概览

| 能力 | 说明 |
|------|------|
| 近体学分区 | 亲密 0.45 m / 个人 1.20 m / 社交 3.60 m / 公共 7.50 m，工作台实时计数 |
| 行人意图预测 | 短时轨迹外推（默认 2.5 s），门口进出意图修正 |
| 社交代价地图 | 静态障碍 + 近体学高斯代价 + 群体中心惩罚 |
| 社交路径规划 | 网格 A* 对比几何最短路与礼仪绕行路径 |
| 通行礼仪 | 走廊会车让行、门口驻停、礼貌接近 |
| 多模式伴行 | 领航 `lead` / 并肩 `side` / 跟随 `follow` / 接近 `approach` |
| 物理安全护栏 | 前方障碍 < 0.55 m，或人体净空 < 0.50 m，进入 `SAFETY_HOLD` |

导航状态：`IDLE` · `APPROACHING` · `PLANNING` · `NAVIGATING` · `YIELDING` · `PASSING` · `ESCORTING` · `SAFETY_HOLD` · `ARRIVED`。

---

## 系统架构

```text
行人感知层          位姿 · 速度 · 群体结构
近体学与预测层      Hall 分区 · 短时轨迹占用
社交代价地图层      障碍 / 个人区 / 群体中心
路径与伴行层        社交 A* · 领航/并肩/跟随
礼仪仲裁与护栏      让行 / 通过 / 急停
服务层              FastAPI REST + WebSocket
```

前端：

- `/` 产品落地页（纯黑营销页）
- `/console` 社交导航工作台（深色侧边栏）

---

## 目录结构

```text
OmniBot-HSN/
├── run.py                          # 一键启动入口
├── requirements.txt
├── pyproject.toml
├── .env.example                    # 端口、近体学与安全阈值模板
├── data/
│   └── campus_map.json             # 展厅地图 · 路点 · 演示剧本
├── omnibot_hsn/
│   ├── config.py
│   ├── schemas/                    # 导航请求 / 编排输出契约
│   ├── perception/                 # 行人跟踪、群体与最近邻
│   ├── social/                     # 近体学 · 预测 · 代价地图
│   ├── planning/                   # 社交 A* · 伴行
│   ├── etiquette/                  # 礼仪状态机
│   ├── expression/                 # 编排 · 安全护栏
│   ├── hal/                        # 仿真底盘
│   ├── bus/                        # 延迟遥测与会话回放
│   └── server/                     # FastAPI + WebSocket
├── web/
│   ├── index.html                  # 产品落地页
│   ├── landing.css
│   ├── console.html                # 社交导航工作台
│   ├── styles.css
│   └── app.js
├── logs/                           # session_replay.jsonl（运行后生成）
└── tests/                          # 端到端自动化测试
```

---

## 快速开始

### 环境要求

- Python >= 3.10
- 浏览器推荐 Chrome / Edge（TTS 体验更完整）

### 安装依赖

```powershell
cd "E:\Workspace\江苏大学合作\项目3：服务机器人人机交互与社交导航系统设计\OmniBot-HSN"
python -m pip install -r requirements.txt
```

### 启动服务

```powershell
python run.py
```

启动后访问：

| 页面 | 地址 |
|------|------|
| 产品落地页 | http://127.0.0.1:8200/ |
| 社交导航工作台 | http://127.0.0.1:8200/console |
| OpenAPI 文档 | http://127.0.0.1:8200/docs |

若页面样式未更新，请强制刷新（`Ctrl + F5`）。

### 运行测试

```powershell
python -m pytest -v
```

### 可选：调整阈值

默认值已可直接演示。需要改端口或近体学、安全距离时：

1. 复制 `.env.example` 为 `.env`
2. 按需修改 `OMNIBOT_HSN_` 前缀的变量（主机、端口、四区距离、栅格分辨率、社交代价权重、最大速度、障碍与人体净空）
3. 重启 `python run.py`

未出现在环境变量中的字段保持 `omnibot_hsn/config.py` 里的默认值。

---

## 工作台使用说明

打开 http://127.0.0.1:8200/console 。进入后会自动跑一遍「拥挤大厅绕行」。热力图与 TTS 默认开启。

1. **拥挤大厅绕行**：观察社交路径绕开人群中心，对比灰色几何最短路。
2. **走廊会车礼仪**：对向行人触发靠右让行。
3. **门口让行**：门口有人进出时驻停。
4. **并肩伴行领航**：与主交互人保持侧向站位前往 204。
5. **礼貌接近迎宾**：进入社交区接近，停在个人区外缘问候。
6. **近距安全驻停**：将「障碍」滑到 `< 0.55 m`，验证 `SAFETY_HOLD`。
7. 可关闭「热力图」只看路径；关闭 TTS 则不再播报。

画布图例：灰色为几何最短路，高亮线为社交路径，圆点为行人及其短时预测，机器人位于当前位姿。

---

## 主要 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 产品落地页 |
| GET | `/console` | 社交导航工作台 |
| GET | `/api/map` | 地图、路点与剧本元数据 |
| GET | `/api/status` | FSM / 本体状态 / 遥测摘要 |
| GET | `/api/telemetry` | 感知、规划、礼仪与端到端延迟摘要 |
| POST | `/api/navigate` | 注入导航请求帧并返回编排结果 |
| POST | `/api/scenario/{key}` | 一键剧本。可选查询参数 `front_obstacle_dist_m` |
| POST | `/api/reset` | 重置会话与仿真状态 |
| WS | `/ws` | 实时交互通道 |

剧本键：`lobby_crowd` / `corridor_pass` / `doorway_yield` / `escort_side` / `polite_approach` / `safety_hold`。

WebSocket 上行 `type`：

| type | 作用 |
|------|------|
| `scenario` | 字段 `scenario_key`，可选 `front_obstacle_dist_m` |
| `navigate` | 字段 `payload` 为导航请求 |
| `reset` | 重置会话 |

下行 `type`：`connected`、`nav_output`、`reset_ack`。

---

## 技术栈

- 后端：Python · FastAPI · Uvicorn · Pydantic · WebSocket
- 前端：原生 HTML / CSS / JS（纯黑产品页 + 深色工作台）
- 规划：网格 A* + 社交代价；礼仪有限状态机
- 记录：`logs/session_replay.jsonl` 会话回放
- 扩展：可对接 ROS 2 实机定位与局部规划（后续）

---

## 与系列产品关系

| 产品 | 定位 |
|------|------|
| OmniBot-MMI · 灵犀智服 | 听得懂、说得清（多模态交互），端口 8000 |
| OmniBot-MCT · 衡准智测 | 站得稳、测得准（建模标定），端口 8100 |
| OmniBot-HSN · 礼行智导 | 走得雅、挨得近（社交导航），端口 8200 |

---

## 版本

当前版本 `0.1.0`（阶段一桌面仿真闭环 Demo）。
