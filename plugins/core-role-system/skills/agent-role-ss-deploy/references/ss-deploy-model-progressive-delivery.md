---
title: "F2 — Progressive Delivery（Canary / Blue-Green / GitOps・流量策略執行機制）"
related: [agent-role-ss-deploy, ss-deploy-model-dora-cd, ss-deploy-model-iac-governance]
type: model-ref
---

# F2：Progressive Delivery — release 步驟的風險攤薄機制

$$\text{核心主張} = \text{部署}(\text{package 到環境}) \perp \text{流量切換}(\text{release 給使用者})\quad\text{兩者解耦}$$

## 機制要件

$$\text{漸進流量遷移} + \text{自動化健康分析} \Rightarrow \text{release 風險} \to \text{可觀測、可回滾之連續動作}\quad(\neq\text{一次性全有全無切換})$$

$$\text{GitOps} = \text{Git repo 為 stage/release 狀態之單一事實來源}\quad\text{（declarative desired state + controller reconcile）}$$

## 策略比較

| 策略 | 風險分布 | 適用場景 |
|---|---|---|
| Canary | 流量漸進遷移，風險攤薄 | 高變更頻率、低容錯（金融/醫療）—可即時止血 |
| Blue-Green | 全有全無切換，風險集中於切換瞬間 | 環境對稱性有保證、切換速度優先場景 |

$$\text{分析視窗}(\text{健康評分}) = \text{有限視窗} + \text{有判定終點}\quad\text{（屬 rollback-ready 步驟延伸，非維運 observe；視窗結束後轉交維運持續 SLI/SLO 監控，唯一合法交接點）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = \text{F1 自動化管道就緒} \to \text{選策略（canary/blue-green）} \to \text{設健康分析視窗+閾值} \to \text{自動流量遷移} \to \text{未達門檻自動 rollback}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out}(\text{自動化管道}) \to F_2\text{.in} \to F_2\text{.out}(\text{漸進釋出} + \text{健康分析視窗}) \to \text{rollback-ready}\quad\text{（回饋 F1 的 Change Failure Rate 量測，四鍵制衡閉環）}$$

## L3 商業存活（具體工具/案例）

- **存活層**：$L_2$ 廣採（Kubernetes 生態系標準做法）；於雲原生系統型態近 $L_3$（多數 K8s 平台原生整合）；非 K8s 系統型態仍多為 $L_2$。
- **起源**：Flagger/Argo Rollouts 社群 + James Governor（RedMonk）「Progressive Delivery」命名（2018）。
- **落地工具**：Argo Rollouts + ArgoCD（canary/blue-green analysis-driven rollout，CNCF 生態活躍專案）、Flagger、feature flag 平台（漸進流量與功能開關疊加）。
- **組合模式**：gitops-bridge pattern——IaC（F3）佈建資源 + GitOps（F2）消費宣告狀態。
