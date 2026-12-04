---
license: mit
task_categories:
- text-generation
language:
- en
tags:
- reinforcement-learning
- agents
- tool-use
---

# Agent-STAR-TravelDataset

This repository contains the synthetic datasets for the paper [Demystifying Reinforcement Learning for Long-Horizon Tool-Using Agents: A Comprehensive Recipe](https://huggingface.co/papers/2603.21972).

Official GitHub Repository: [WxxShirley/Agent-STAR](https://github.com/WxxShirley/Agent-STAR)

## Dataset Description

The Agent-STAR TravelDataset provides over **17K** synthetic queries designed for the **TravelPlanner** testbed. TravelPlanner is a long-horizon tool-use environment where agents must iteratively call tools to satisfy multifaceted constraints. This dataset supports the **STAR [Data Synthesis → SFT → RL]** pipeline presented in the paper.

### Dataset Files

| Data | Description |
|---|---|
| `TravelPlanner_Val180.jsonl` | Official TravelPlanner validation set of 180 instances |
| `TravelTotal_17K.jsonl` | All **17K+** synthetic queries after element sampling, feasibility checking, and back-translation |
| `Travel_Mixed_1K_RL.jsonl` | Default **1K** RL training set with **mixed difficulty** |
| `Travel_{Difficulty}_1K.jsonl` | Difficulty-specific **1K** sets (Easy / Medium / Hard) for controlled experiments |

## Usage

To generate your own training samples or run inference using these datasets, please follow the instructions and environment setup provided in the [official GitHub repository](https://github.com/WxxShirley/Agent-STAR). Note that you will also need the [Travel Database](https://huggingface.co/datasets/xxwu/Agent-STAR-TravelDatabase) (CSV files) for environment interaction.

## Citation

```bibtex
@misc{wu2026agentstar,
      title={Demystifying Reinforcement Learning for Long-Horizon Tool-Using Agents: A Comprehensive Recipe}, 
      author={Xixi Wu and Qianguo Sun and Ruiyang Zhang and Chao Song and Junlong Wu and Yiyan Qi and Hong Cheng},
      year={2026},
      eprint={2603.21972},
      archivePrefix={arXiv},
      primaryClass={cs.LG},
      url={https://arxiv.org/abs/2603.21972}, 
}
```