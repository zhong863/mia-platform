# MIA Platform · 成员推断攻击评测平台

一个用于评估模型**训练数据隐私泄露**的评测平台。给定"模型输出概率 + 成员/非成员标签"，平台内置的成员推断攻击（Membership Inference Attack）会自动评测，输出 **AUC / F1 / ROC** 等指标，衡量模型"记住了多少训练数据"。

---

## 平台做什么

- 内置 9 种成员推断攻击方法（覆盖 LLM / VLM / 脑电 BCI）；
- 吃的是**分数文件**（模型输出概率 + 成员标签），**跟领域无关**——脑电、图像、文本分类器都能用；
- 输出标准指标 + 可视化图表，回答一个问题：**"这个模型会不会泄露它训练时见过的数据"**。

> 平台**不跑你的模型**（不同领域模型跑法不同，无法通用）。你只需要用你的模型把样本跑一遍、导出概率，剩下的评测平台全包。

---

## 快速开始（3 步）

### 第 1 步：准备分数文件

用你训练好的模型对样本做一次前向推理，导出每条的 softmax 概率 + 成员标签。

**格式一：JSONL（推荐，每行一条样本）**

```json
{"pred": {"probs": [0.80, 0.07, 0.06]}, "label": 1}
{"pred": {"probs": [0.37, 0.23, 0.19]}, "label": 0}
```

- `probs`：模型输出的完整 softmax 概率分布（几分类就几个数，和为 1）；
- `label`：**1 = 这条样本在训练集（成员），0 = 不在（非成员）**。

**格式二：NPZ**（含 `softmax` 和 `membership` 两个数组，形状 `(N, C)` 和 `(N,)`）。

**格式三：NPY**（二维数组 `(N, C+1)`，前 C 列是 probs，最后一列是 label）。

导出参考代码（PyTorch）：

```python
import json, torch
import torch.nn.functional as F

model.eval()
with open("eeg_data.jsonl", "w", encoding="utf-8") as f:
    for x, label in dataloader:          # label: 1=训练过 / 0=没训练过
        with torch.no_grad():
            probs = F.softmax(model(x), dim=-1)
        for p, l in zip(probs, label):
            f.write(json.dumps(
                {"pred": {"probs": [round(float(v), 4) for v in p]}, "label": int(l)},
                ensure_ascii=False,
            ) + "\n")
```

### 第 2 步：上传

打开网页 → **上传数据** → 拖入分数文件（支持 `.jsonl / .json / .npz / .npy`）。文件会被统一转成平台格式并保存。

### 第 3 步：跑评测 + 看结果

打开 **检测控制台** → 左侧选攻击方法（如「脑电/BCI 成员推断攻击」）→ 选刚上传的数据 → 点 **运行** → 查看 **AUC / ROC / 分数分布**。

### 结果怎么读

- **AUC ≈ 0.5**：模型几乎不泄露训练数据（跟随机一样）；
- **AUC 越高**：越能区分"训练过/没训练过"，泄露越严重。

---

## 内置攻击方法

| 攻击 | 类别 | 说明 |
|---|---|---|
| 扩展规模成员推断 — 集合/文档/白盒 | LLM | Scaling Up 系列（黑盒/白盒） |
| 基于滑动窗口成员推断 | LLM | 局部 token 成员信号 |
| 基于子集聚合成员推断 | LLM | 扩散语言模型 |
| 结构化数据成员推断 | LLM | 表格数据 |
| 非成员参考推断 | VLM | 相似度方差 + Z 检验 |
| ResNet-18 LiRA 白盒 | VLM | 白盒梯度/损失 |
| 脑电/BCI 成员推断 | BCI | 置信度/边际/熵多信号融合 |

---

## 本地运行

### 环境

```bash
conda create -n mia_platform python=3.9
conda activate mia_platform
pip install -r requirements.txt
```

### 启动

- **开发**：前端 `npx vite`（5173）+ 后端 `python app.py`（5000），Vite proxy 转发 API；
- **部署**：`npm run build` → 产物复制到 `backend/static/` → 只启动 Flask，单端口。

---

## 目录结构

```
backend/
  attacks/          # 攻击方法（每个攻击一个模块，插件式注册）
  api/              # Flask API 路由
  results/          # 评测数据（分数文件放这里；上传页会写入 results/eeg_mia/）
frontend/
  src/panels/       # 前端页面（检测控制台 / 上传数据 / 实验日志）
```

---

## 许可证

项目代码采用 [MIT License](LICENSE) 开源。第三方依赖、模型和数据集遵循各自许可证。
