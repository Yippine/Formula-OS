---
name: repo-archive
description: "封存 repo 至 repos/archived/。User-only。"
argument-hint: [slug]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [repos-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---

# Repo Archive
## 定義
$$\text{RepoArchive} = \text{SlugResolve} \to \text{ConfirmCheck} \to \text{Move} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{封存須先確認，移至 repos/archived/，不刪除}；\;∵\;\text{Archive≠Delete，可復原}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，操作 .ai-core/repos/。

## Step 1: SlugResolve
$$\text{slug} = \text{args}[0] \mid \text{Ask}(\text{"請提供 repo slug"})$$

$$\sim(\texttt{.ai-core/repos/\{slug\}/REPO.md} \;\exists) \to \text{錯誤：找不到 repo，用 repo-sort 確認 slug}$$

## Step 2: ConfirmCheck
$$\text{ConfirmCheck}: \text{顯示警告} \to \text{等待使用者確認（user-only）}$$

```
⚠️  即將封存 repo：{slug}

  From:  .ai-core/repos/{slug}/
  To:    .ai-core/repos/archived/{slug}/

  Archive ≠ Delete：所有研究文件保留，僅移動位置。
  確認封存？(y/N)
```

$$\text{N 或空白} \to \text{取消，不進行任何操作}$$

## Step 3: Move
$$\text{Move}: \texttt{mkdir -p} \to \texttt{mv} \quad \text{（保留整個目錄樹）}$$

```bash
mkdir -p ".ai-core/repos/archived/"
mv ".ai-core/repos/{slug}/" ".ai-core/repos/archived/{slug}/"
```

$$\text{Archive 律}: \texttt{.ai-core/repos/archived/\{slug\}/} \supset \{REPO.md,\; references/,\; resources/,\; .cache/\}$$

## Step 4: Confirm
```
✅ Repo archived

slug:    {slug}
From:    .ai-core/repos/{slug}/
To:      .ai-core/repos/archived/{slug}/

Archive ≠ Delete：所有研究文件完整保留。
```

---

$$\delta(\text{repo-archive}) = \text{SlugResolve} \to \text{ConfirmCheck}(\text{user-only}) \to \text{Move}(\text{mv}{\to}\texttt{repos/archived/\{slug\}/}) \to \text{Confirm}$$
