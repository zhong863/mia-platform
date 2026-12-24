from __future__ import annotations

import json
import os
from typing import Any, Dict, List

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve

from attacks.base import AttackResult, BaseAttack
from core.metrics import tpr_at_low_fpr
from core.visualizer import (
    area_distribution_chart,
    line_chart,
    metrics_table,
    roc_curve_chart,
    steps_chart,
)


def _derive_signals(pred: Dict[str, Any]) -> Dict[str, float]:
    """从模型输出推导成员推断信号。优先读完整概率分布 probs，回退到单一置信度。"""
    probs = pred.get("probs")
    signals: Dict[str, float] = {}

    if isinstance(probs, (list, tuple)) and len(probs) >= 2:
        p = np.asarray(probs, dtype=float)
        p = p / (p.sum() + 1e-12)
        order = np.sort(p)[::-1]
        signals["confidence"] = float(order[0])
        signals["margin"] = float(order[0] - order[1])
        signals["entropy"] = float(-np.sum(p * np.log(p + 1e-12)))
    else:
        conf = pred.get("confidence", pred.get("score"))
        if conf is not None:
            signals["confidence"] = float(conf)
    return signals


class BCIMembershipAttack(BaseAttack):
    """脑电 / BCI 模型的黑盒成员推断攻击（多信号融合）。

    数据格式（统一，放在 results/eeg_mia/ 下）：
      每条样本一行 JSON，推荐提供完整概率分布：
        {"pred": {"probs": [0.93, 0.04, 0.02, 0.01]}, "label": 1}
      也兼容单一置信度：
        {"pred": {"confidence": 0.93}, "label": 1}
      - probs：模型输出的完整 softmax 概率分布（各类别概率，和为 1）
      - confidence：最大 softmax 概率
      - label：1 = 成员（在训练集），0 = 非成员（不在训练集）

    从 probs 提取 3 个信号（置信度 / 边际 / 低熵），再用逻辑回归融合，
    比单一置信度阈值攻击更强。
    """

    name = "bci_membership_inference"
    display_name = "脑电/BCI 成员推断攻击"
    description = (
        "面向脑电（EEG）等分类模型的黑盒成员推断攻击。从模型输出分布提取置信度、边际、熵多个信号，"
        "训练融合评分器计算 AUC 与 F1，评估模型是否泄露训练样本信息。"
    )
    category = "bci"
    access = "blackbox"

    def get_default_params(self) -> Dict[str, Any]:
        return {}

    def discover_data(self, results_dir: str) -> Dict[str, Any]:
        root = os.path.join(results_dir, "eeg_mia")
        items: List[Dict[str, str]] = []
        if os.path.isdir(root):
            for fname in sorted(os.listdir(root)):
                if fname.lower().endswith((".jsonl", ".json")):
                    items.append({
                        "label": os.path.splitext(fname)[0],
                        "path": os.path.join(root, fname),
                    })
        return {"type": "simple", "data": items}

    def load_scores(self, data_path: str) -> Dict[str, Any]:
        if not os.path.exists(data_path):
            raise FileNotFoundError(data_path)
        with open(data_path, "r", encoding="utf-8") as f:
            text = f.read().strip()
        if not text:
            raise ValueError(f"Empty score file: {data_path}")

        if text.lstrip().startswith("["):
            records = json.loads(text)
        else:
            records = [json.loads(line) for line in text.splitlines() if line.strip()]

        samples: List[Dict[str, Any]] = []
        for r in records:
            pred = r.get("pred", {}) if isinstance(r.get("pred"), dict) else {}
            label = r.get("label")
            if label is None:
                continue
            signals = _derive_signals(pred)
            if not signals:
                continue
            samples.append({"signals": signals, "label": int(label)})

        if not samples:
            raise ValueError(
                "No valid samples found. Expected each line: "
                "{'pred': {'probs': [...]}, 'label': 1} or {'pred': {'confidence': 0.93}, 'label': 1}"
            )
        return {"samples": samples}

    def run(self, scores: Dict[str, Any], params: Dict[str, Any]) -> AttackResult:
        samples = scores["samples"]
        y = np.array([s["label"] for s in samples], dtype=int)
        n = len(samples)
        if len(np.unique(y)) != 2:
            raise ValueError("Both member (label=1) and non-member (label=0) samples are required")

        # 所有样本都提供完整分布时，使用多信号；否则回退到单置信度
        use_multi = all(
            "margin" in s["signals"] and "entropy" in s["signals"] for s in samples
        )
        if use_multi:
            F = np.array([
                [s["signals"]["confidence"], s["signals"]["margin"], -s["signals"]["entropy"]]
                for s in samples
            ], dtype=float)
            feature_names = ["置信度", "边际", "低熵"]
        else:
            F = np.array([[s["signals"]["confidence"]] for s in samples], dtype=float)
            feature_names = ["置信度"]

        # 每个信号各自的 AUC
        per_signal_auc: Dict[str, float] = {}
        for j, name in enumerate(feature_names):
            col = F[:, j]
            per_signal_auc[name] = float(roc_auc_score(y, col)) if len(np.unique(col)) >= 2 else 0.5

        # 逻辑回归融合各信号
        mu = F.mean(axis=0)
        sd = F.std(axis=0) + 1e-9
        Fs = (F - mu) / sd
        clf = LogisticRegression(max_iter=1000)
        clf.fit(Fs, y)
        combined = np.asarray(clf.decision_function(Fs), dtype=float)
        combined_auc = float(roc_auc_score(y, combined))

        fpr, tpr, _ = roc_curve(y, combined)

        # 融合分数上的最优 F1
        best_f1, best_thr = 0.0, None
        for th in np.unique(combined):
            pred = (combined >= th).astype(int)
            tp = int(np.sum((pred == 1) & (y == 1)))
            fp = int(np.sum((pred == 1) & (y == 0)))
            fn = int(np.sum((pred == 0) & (y == 1)))
            precision = tp / (tp + fp) if (tp + fp) else 0.0
            recall = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
            if f1 > best_f1:
                best_f1, best_thr = f1, th

        members_combined = combined[y == 1].tolist()
        non_members_combined = combined[y == 0].tolist()

        charts = [
            roc_curve_chart(
                [round(x, 4) for x in fpr],
                [round(x, 4) for x in tpr],
                combined_auc,
                title="融合评分器 ROC 曲线",
            ),
            line_chart(
                x_values=feature_names,
                y_values=[round(per_signal_auc[n], 4) for n in feature_names],
                x_label="信号",
                y_label="AUC",
                title="各信号成员推断 AUC 对比",
                label="AUC",
                baseline=0.5,
                description_zh="单个信号的 AUC，以及融合后（逻辑回归）的综合 AUC。融合通常最高。",
                description_en="Per-signal AUC, plus the combined (logistic-regression) AUC. The combined score is usually highest.",
            ),
            area_distribution_chart(
                members_combined,
                non_members_combined,
                title="融合分数分布（成员 vs 非成员）",
            ),
            metrics_table(
                [
                    {"指标": "融合 AUC", "数值": round(combined_auc, 4)},
                    {"指标": "融合最优 F1", "数值": round(best_f1, 4)},
                    *[
                        {"指标": f"AUC（{name}）", "数值": round(per_signal_auc[name], 4)}
                        for name in feature_names
                    ],
                    {"指标": "成员样本数", "数值": int(np.sum(y == 1))},
                    {"指标": "非成员样本数", "数值": int(np.sum(y == 0))},
                ],
                title="评测指标",
            ),
            steps_chart(
                [
                    {
                        "key": "1",
                        "title_zh": "提取多信号",
                        "title_en": "Extract multiple signals",
                        "content_zh": "从模型完整输出分布里提取置信度、边际（top1-top2）、熵三个信号。",
                        "content_en": "Extract confidence, margin (top1-top2), and entropy from the model's full output distribution.",
                    },
                    {
                        "key": "2",
                        "title_zh": "逻辑回归融合",
                        "title_en": "Logistic-regression fusion",
                        "content_zh": "把多个信号标准化后训练一个逻辑回归评分器，融合成单一成员分数。",
                        "content_en": "Standardize the signals and train a logistic regression to fuse them into one membership score.",
                    },
                    {
                        "key": "3",
                        "title_zh": "AUC 评估",
                        "title_en": "AUC evaluation",
                        "content_zh": "AUC 越高，说明越能区分成员与非成员，模型泄露训练样本的风险越大。",
                        "content_en": "Higher AUC means members and non-members are more separable, i.e. higher training-data leakage.",
                    },
                ],
                title="检测原理",
            ),
        ]

        metrics = {
            "auc": round(combined_auc, 4),
            "f1": round(best_f1 * 100, 2),  # percent, same scale as other attacks
            **tpr_at_low_fpr(fpr, tpr),
            "num_members": int(np.sum(y == 1)),
            "num_non_members": int(np.sum(y == 0)),
            "per_signal_auc": {k: round(v, 4) for k, v in per_signal_auc.items()},
        }

        return AttackResult(
            attack_name=self.name,
            metrics=metrics,
            scores=combined.tolist(),
            labels=y.tolist(),
            params=params,
            charts=charts,
            extra={},
        )
