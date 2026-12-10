# 评测数据与模型准备（Evaluation Data & Models）

成员推断攻击评测平台在运行攻击前，需要两类外部资源：

1. **预计算结果数据** —— 放在项目根目录的 `results/` 下；
2. **目标模型权重** —— 从 HuggingFace 下载。

> 说明：`results/` 已加入 `.gitignore`，**运行结果数据不随仓库分发**，请按下方说明从 HuggingFace 下载后放到本地。

---

## 1. 预计算结果数据（`results/`）

每个攻击方法在 `backend/attacks/<name>/` 中定义，运行时通过 `discover_data()` 扫描 `results/` 下的对应子目录。数据分两部分来源：

### A. Scaling 系列（Collection / Document / FT / Continual Training）

```bash
wget https://huggingface.co/datasets/haritzpuerto/scaling_mia/resolve/main/results.zip
unzip results.zip -d results/
```

（国内网络可用镜像前缀：`https://hf-mirror.com`）

### B. 其余攻击（Reference / SAMA / Sent / Tab / WBC / Whitebox / ResNet-LiRA）

下载 `reference_mia.zip`（约 718 MB），解压到 `results/`：

```bash
wget <HuggingFace 下载链接>
unzip reference_mia.zip -d results/
```

解压完成后，`results/` 应包含以下子目录：

```
results/
├── collection_mia/          # Scaling — Collection
├── continual_training/      # Scaling — Continual Training
├── doc_mia/                 # Scaling — Document
├── FT/                      # Scaling — Fine-tune
├── reference_mia/           # Reference Non-member Inference
├── resnet_lira_whitebox/    # ResNet-18 LiRA（白盒）
├── sama_results/            # Subset-Aggregated Membership Attack
├── sent_mia/                # Sentence-level MIA
├── tab_results/             # Tabular Membership Inference
├── wbc_results/             # Window-Based Comparison Attack
└── whitebox_mia/            # Scaling — Whitebox Enhanced
```

---

## 2. 目标模型权重（HuggingFace）

运行攻击所需的目标模型权重均从 HuggingFace 下载（模型文件较大，不随仓库分发）：

| 攻击 / 数据 | 模型（HuggingFace ID） |
|---|---|
| Scaling（LLM） | `EleutherAI/pythia-2.8b`、`EleutherAI/pythia-6.9b` |
| Reference | `meta-llama/Llama-1.5-7b`（及对应 vendor 版本） |
| SAMA | `GSAI-ML/LLaDA-8B-Base` |

> 下载模型后，请根据各攻击的 `discover_data()` / 配置要求，将模型路径配置到相应位置（具体见各攻击模块的说明）。

---

## 3. 目录配置

后端通过 `RESULTS_DIR` 指定数据目录，默认指向项目根目录的 `results/`（见 `backend/config.py`）。如需自定义，可修改该配置或设置环境变量。
