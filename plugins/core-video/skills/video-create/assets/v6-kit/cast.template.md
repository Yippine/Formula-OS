---
title: "角色造型卡（v6 暫用素材＝i28 推薦款；定案後只改本卡路徑 → 重跑 build_v6.py → 重渲）"
video: {SLUG}
cast_source: config/creator-profile.md#cast ＋ references/i28-review-pack-report.md（推薦款）
created: 2026-11-14
---
## 角色

### 主持人（host）
| 欄 | 值 |
|---|---|
| 介紹卡 | {creator_title_zh} {creator_name_zh}／{CREATOR_NAME_EN} · {creator_title_en} |
| 穿搭 | 工裝（i28 推薦；忍者為輔；嘻哈版鞋上有類似品牌勾勾，禁用） |
| 形象 | 賽博龐克配件：青色反光條戰術背心 |
| 髮型 | 前刺（textured fringe, spiky front） |
| 表情組 | talk／smile |
| 姿勢組 | sofa-sit／sofa-sit-talk／sofa-sit-gesture |
| 頭像 | .ai-core/tasks/260101-demo-245d0a/references/i25-photos/avatar/me-avatar-512.png |
| 坐姿 | {creator-profile host_placeholder：英文人聲 bilingual-en／中文人聲 bilingual-zh} |
| 坐姿說話 | {creator-profile host_placeholder：英文人聲 bilingual-en／中文人聲 bilingual-zh} |
| 坐姿手勢 | {creator-profile host_placeholder：英文人聲 bilingual-en／中文人聲 bilingual-zh} |
| 照片 | .ai-core/tasks/260101-demo-245d0a/references/i25-photos/retouch/p7-retouch.png |
| 聲音 | 暫用 kokoro:am_michael -10%（--lexicon 依 creator-profile creator_name 讀音）；定案＝本人錄音 clean 版（i28），-16 LUFS |

### AI 搭檔（pet）
| 欄 | 值 |
|---|---|
| 介紹卡 | AI 寵物 大 UU／BIG UU · AI PET |
| 形象 | 賽博龐克金屬外殼 AI 機器人寵物：i28 R1 坐墊機甲（待使用者審定） |
| 頭像 | .ai-core/tasks/260101-demo-245d0a/references/i28-review-pack/uu-robot/avatar/R1-cushion-mech-r2-s51-avatar-512.png |
| 頭像說話 | .ai-core/tasks/260101-demo-245d0a/references/i28-review-pack/uu-robot/avatar/R1-cushion-mech-r2-s51-talk-avatar-1024.png |
| 坐姿 | .ai-core/tasks/260101-demo-245d0a/references/i28-review-pack/uu-robot/cutout/R1-cushion-mech-r2-s51.png |
| 坐姿說話 | .ai-core/tasks/260101-demo-245d0a/references/i28-review-pack/uu-robot/cutout/R1-cushion-mech-r2-s51-talk.png |
| 聲音 | 暫用 kokoro:af_heart +5%；定案＝使用者錄音 cleanonly 不變調版（i28），-16 LUFS |

## 本片差異
- （無；照頻道預設）

## prompt 骨架（給 image-create）
{creator_name_en} wearing utility vest, cargo pants, tactical straps, cyan neon strips, textured fringe spiky front hair, sitting on a cream sofa, cyberpunk rim light ＋ S1／S2
負面：long hair, buzz cut, shorts with long white socks, tank top, brand logo on shoes
