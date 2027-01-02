---
name: technical-workflow-doc
description: "Use when writing workflow docs for non-algorithmic readers."
version: 1.0.0
---

# Technical Workflow Documentation

Write clear, professional workflow and architecture documents for non-algorithmic stakeholders (product, business, engineering).

## Procedure

1. **Frame around the vertical domain**: Title and introduce the document using the specific domain (e.g., Document Information Extraction) rather than generic LLM fine-tuning.
2. **Cover all active pipelines and stages**:
   - Include every active modality/route (e.g., both text and visual/multimodal routes).
   - Include both SFT and advanced RL/preference-alignment stages (e.g., RFT, DPO, GRPO) when present in the project.
   - Explain underlying data mechanics (e.g., multi-scene dataset mixing/concatenation vs. proportional sampling) without exposing code.
3. **Integrate the tech stack by role**: Explain how orchestration, tracking, and inference tools (e.g., DVC, MLflow, SGLang) collaborate without listing raw commands. For training frameworks (such as LLaMA-Factory), omit the framework name and instead describe the underlying principles and execution steps (e.g., distributed training engine with PyTorch, PEFT, and DeepSpeed).
4. **Weave operational details inline**: Integrate memory control, convergence, RL safeguards, and evaluation hygiene directly into the corresponding workflow steps rather than creating a separate "practical tips" or "lessons learned" section.
5. **For experiment research reports, lead with a per-topic Mermaid flowchart**: Give every research direction its own `flowchart` showing the sequence of experiments, decision branches, positive/negative outcomes, and the current stopping point. When one document covers two directions, give each direction a separate diagram. Keep the diagram to the main narrative; put detailed readings in the prose below it.
6. **Validate before delivery**: Check that every Mermaid fence is closed, every diagram starts with `flowchart`, brackets and braces are balanced, and every relative Markdown link resolves. A visually plausible diagram that fails to render is not a completed report.

## Style & Content Rules

- **Professional tone**: Use standard technical terms; avoid colloquial metaphors or analogies (e.g., never use phrases like "专项培训" or "毕业合体").
- **No audience-meta opening**: Omit opening disclaimers such as "面向非算法……"; introduce the system and vertical domain directly.
- **No code-level identifiers**: Omit internal DVC stage names, YAML keys, script names, CLI flags, and internal file paths unless explicitly requested.
- **Verify before overwriting**: Always read existing target files in full before updating them.
