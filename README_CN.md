# VAA-LLM：视觉-语言引导的交通信号控制

<p align="center">
  <img src="assets/vaa-llm-banner.png" alt="VAA-LLM 宣传图 —— 视觉-语言引导的交通异常侦探" width="100%">
</p>

> 全局视觉-语言模块从路网热力图中识别拥堵模式，将得到的全局上下文注入到 LLMLight 风格的局部相位智能体中，由其在每个路口决定下一相位。

简体中文 | [English](README.md)

> [!NOTE]
> **项目状态。** 研究原型代码。默认入口在内置的 mock 环境上端到端可运行，无需任何外部 API key。仓库包含 CityFlow 适配模板，但目前是占位实现，详见 [Roadmap](#roadmap)。

---

## 概览

VAA-LLM 将「感知」与「控制」解耦：

```text
交通状态 ─► 路网热力图 ─► VLM 全局感知
                              │
                              ▼
                    全局引导上下文
                    （异常路口 / 受影响走廊 / 严重程度）
                              │
                              ▼
        各路口状态 ─► LLMLight 局部智能体 ─► 相位决策
                                                │
                                                ▼
                                         信号控制命令
                                  （路口 ID、相位、固定绿灯时长）
```

- **全局感知（VLM）。** 视觉-语言模型读取渲染好的路网热力图与结构化交通状态，输出异常路口集合、受影响走廊、整体严重程度，以及每个路口的判断理由。
- **局部控制（LLMLight）。** 每个路口运行一个 LLMLight 风格的智能体，结合本地排队状态与注入的全局上下文，从 `{ETWT, NTST, ELWL, NLSL}` 中选择下一相位。
- **决策变量。** 模型仅生成**相位**。绿灯时长固定为实验设定的 `decision_interval_seconds`。本版本不声称对绿灯时长做自适应优化。

## 主要特性

- **两阶段 VLM 引导流水线**，全局与局部模块之间通过显式 JSON 引导契约通信。
- **零密钥、可复现 demo。** `run_demo.py` 完全运行在合成路网上，VLM/LLM 客户端使用 mock 实现，无需 API 调用即可走完整个控制回路。
- **真实 LLM/VLM 模式**通过兼容 OpenAI 协议的客户端接入，密钥由 `LLM_API_KEY` / `LLM_BASE_URL` 环境变量提供。
- **仿真器中立接口。** 自定义仿真器只需输出 `NetworkState` 并消费 `SignalCommand` 列表即可对接。

## 仓库结构

```text
outputcode/
├── run_demo.py                      # 入口：合成路网 + mock 或真实 LLM
├── run_cityflow_experiment.py       # CityFlow 适配模板（占位）
├── requirements.txt
├── .env.example                     # LLM 凭证模板
├── vaa_llm/
│   ├── controller.py                # 协调全局感知与局部智能体
│   ├── vlm_global_perception.py     # 全局异常 / 走廊检测
│   ├── llmlight_local_agent.py      # 局部相位智能体（LLMLight 风格）
│   ├── llm_client.py                # 兼容 OpenAI 协议的客户端封装
│   ├── renderer.py                  # 路网热力图渲染
│   ├── mock_env.py                  # 合成网格交通环境
│   ├── metrics.py
│   └── types.py                     # NetworkState / SignalCommand / 引导契约
├── configs/                         # 实验配置占位
├── scripts/                         # 辅助脚本占位
├── src/vva_llm_traffic/             # 扩展模块（cityflow / control / vision / experiments）
└── demo_outputs/                    # 生成的热力图与指标
```

## 安装

需要 Python ≥ 3.9。

```bash
git clone <this-repository>.git
cd outputcode
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` 只包含运行所需的最小依赖（`pillow`、`python-dotenv`）。CityFlow、真实 OpenAI SDK 等可选集成请按需另行安装。

## 快速开始

在 `3 × 4` 合成网格上运行 16 步、不需要 API key 的 demo：

```bash
python run_demo.py --steps 16
```

输出位置：

```text
demo_outputs/
├── heatmap_step_*.png      # 每个感知步生成的路网热力图
├── step_metrics.csv        # 逐步排队 / 异常 / 命令数指标
└── summary.json            # 本次运行的汇总指标
```

常用参数：

```bash
python run_demo.py \
  --steps 20 \
  --rows 3 --cols 4 \
  --decision-interval 30 \
  --perception-interval 60 \
  --control-scope all \
  --output-dir demo_outputs_test
```

| 参数 | 含义 |
| --- | --- |
| `--steps` | 仿真控制步数 |
| `--rows`, `--cols` | mock 路网网格大小 |
| `--decision-interval` | 相位决策间隔（同时也是固定绿灯时长），单位秒 |
| `--perception-interval` | 全局 VLM 感知刷新间隔，单位秒 |
| `--control-scope all` | 对全部路口做局部控制 |
| `--control-scope candidates` | 仅对全局模块识别出的异常 / 走廊路口做控制 |

## 接入真实 VLM / LLM

复制凭证模板并填入自己的取值：

```bash
cp .env.example .env
```

或直接在 shell 中导出环境变量：

```bash
export LLM_API_KEY="your_api_key_here"
export LLM_BASE_URL="https://api.openai.com/v1"
export VLM_MODEL="gpt-5.5"
export LOCAL_LLM_MODEL="gpt-5.5"
```

启用真实模型调用：

```bash
python run_demo.py --use-real-llm \
  --vlm-model "$VLM_MODEL" \
  --local-model "$LOCAL_LLM_MODEL"
```

API key **只**从环境变量 / `.env` 读取，绝不写进源码。请勿提交 `.env` 文件。

## 复现 demo 结果

mock 模式下 demo 在固定 seed 下是确定性的，可按下列命令端到端复现一次基线运行：

```bash
python run_demo.py \
  --steps 16 --rows 3 --cols 4 --seed 7 \
  --decision-interval 30 --perception-interval 60 \
  --output-dir demo_outputs
```

会重新生成 `demo_outputs/heatmap_step_*.png`、`demo_outputs/step_metrics.csv` 与 `demo_outputs/summary.json`。数值可复现性仅在 mock 模式下成立；真实 LLM 调用结果取决于服务方。

## 接口约定

**全局感知输出。**

```json
{
  "anomaly_ids": ["intersection_1_2"],
  "corridor_ids": ["intersection_1_1", "intersection_1_3"],
  "severity": 0.67,
  "summary": "largest queue is concentrated near intersection_1_2",
  "reason_by_intersection": {
    "intersection_1_2": "highest queue concentration",
    "intersection_1_1": "affected corridor"
  }
}
```

**局部智能体输出。** 单个相位代码：

```text
ETWT  东西直行
NTST  南北直行
ELWL  东左 / 西左
NLSL  北左 / 南左
```

**控制器输出。**

```python
SignalCommand(
    intersection_id="intersection_1_2",
    phase="NTST",
    duration_seconds=30.0,
)
```

## 接入自定义仿真器

VAA-LLM 是仿真器中立的。要接入自己的仿真环境，只需构造 `NetworkState` 快照：

```python
from vaa_llm.types import LocalIntersectionState, MovementState, NetworkState

state = NetworkState(
    step=current_step,
    intersections={
        "intersection_1_2": LocalIntersectionState(
            intersection_id="intersection_1_2",
            row=1, col=2,
            current_phase="NTST",
            movements={
                "ETWT": MovementState(queue=12.0),
                "NTST": MovementState(queue=35.0),
                "ELWL": MovementState(queue=4.0),
                "NLSL": MovementState(queue=6.0),
            },
        )
    },
)
```

然后调用控制器并把命令映射回仿真器：

```python
from vaa_llm.controller import VLMInjectedLLMLightController

controller = VLMInjectedLLMLightController(
    decision_interval_seconds=30,
    perception_interval_seconds=60,
)
commands = controller.commands(state, sim_seconds=120)
```

`run_cityflow_experiment.py` 提供了 CityFlow 风格的适配骨架，使用者需要在其中实现 `build_network_state(engine, roadnet)` 与 `apply_commands(engine, commands)`，对接到自己的公开基准文件。

## Roadmap

- [ ] 把 `run_cityflow_experiment.py` 接入公开 CityFlow 基准并给出基线指标。
- [ ] 提供跨多 seed 的吞吐量 / 平均行程时间评测脚本。
- [ ] 在 `configs/` 下提供参考实验配置。
- [ ] 在 `vaa_llm/` 中开放 prompt 模板与消融开关。

欢迎以 Issue / PR 的形式参与共建。

## 致谢（Acknowledgements）

本项目在思路上受到既有开源工作的启发，特别是：**LLMLight**（LLM-as-traffic-controller 范式）与 **CityFlow**（多路口交通仿真器）。仓库的整体结构与评测约定也参考了交通信号控制强化学习社区的通行做法。

## 许可证（License）

本项目计划以 OSI 认可的宽松许可证发布——**MIT 或 Apache-2.0**（待定）。在仓库根目录添加 `LICENSE` 文件之前，源代码默认保留作者全部权利，转载与二次分发请先联系维护者。

## 联系方式

问题与功能建议请通过 Issue / Pull Request 反馈。
