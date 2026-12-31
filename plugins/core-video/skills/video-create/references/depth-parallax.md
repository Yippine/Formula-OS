---
title: "video-create 照片空間化：深度視差＋物件拆層（261019 重慶 8D POV 實證）"
domain: work
tags: [video-create, compose, parallax, depth, photo]
status: published
created: 2026-10-19
---

# 照片空間化（給 S7 撰寫者）

$$\text{PhotoSpaceLaw}: \text{照片幕} = \underbrace{\text{depth\_layers}}_{\text{走路／轉頭／推近有視差}} \oplus \underbrace{\text{split\_object}}_{\text{主角真的動}}；\;\text{只做 Ken Burns＋HUD 疊字}\Rightarrow\text{QG7 判 slideshow-risk FAIL}$$

## 1. 深度三層視差（`scripts/depth_layers.py`）

```bash
python3 scripts/depth_layers.py <vd> comp/img/a.jpg comp/img/b.jpg [--abs b=0.22,0.5]   # 自動入帳（derive＋model 旗標）
```

先看 `design/depth-<stem>.jpg`：主體（塔、碑、車廂）要是一整塊亮區。天空佔大片時改 `--abs`（分位數會把 96% 判成 mid）。

comp 端（far 畫滿版並 clamp；mid／near 對齊同一焦點，不 clamp）：

```js
function drawShot(ctx, key, c) {               // c = {fx, fy, s, ox, oy, rot, a}
  const im = IMG[key]; const k = Math.max(W / im.width, H / im.height) * c.s; const iw = im.width * k, ih = im.height * k;
  let x = W / 2 - c.fx * iw, y = H / 2 - c.fy * ih;
  x = Math.min(0, Math.max(W - iw, x)); y = Math.min(0, Math.max(H - ih, y));
  ctx.save(); ctx.globalAlpha = c.a == null ? 1 : c.a;     // 透明度一律走 c.a（外層設 globalAlpha 會被這行蓋掉）
  ctx.translate(W / 2 + (c.ox || 0), H / 2 + (c.oy || 0)); ctx.rotate(c.rot || 0); ctx.translate(-W / 2, -H / 2);
  ctx.drawImage(im, x, y, iw, ih); ctx.restore();
  return { x, y, iw, ih, ox: c.ox || 0, oy: c.oy || 0 };
}
function drawOver(key, g, c, o) {               // 與底板 g 同一映射；o = {r, dx, dy, rot, pv, a}
  const iw = g.iw * (o.r || 1), ih = g.ih * (o.r || 1), P = [g.x + c.fx * g.iw, g.y + c.fy * g.ih];
  bg.save(); bg.globalAlpha = o.a == null ? 1 : o.a;
  bg.translate(W / 2 + g.ox, H / 2 + g.oy); bg.rotate(c.rot || 0); bg.translate(-W / 2, -H / 2);
  if (o.rot) { bg.translate(o.pv[0], o.pv[1]); bg.rotate(o.rot); bg.translate(-o.pv[0], -o.pv[1]); }
  bg.drawImage(IMG[key], P[0] - c.fx * iw + (o.dx || 0), P[1] - c.fy * ih + (o.dy || 0), iw, ih); bg.restore();
}
function drawLayers(key, c) {                   // c 另收 dz（近景額外放大）、turn（轉頭）、lift、nrot＋pivot（近景擺盪）
  const g = drawShot(bg, key + '-far', c);
  [['mid', 0.5], ['near', 1]].forEach(([nm, f]) => {
    const pv = c.pivot ? [g.x + c.pivot[0] * g.iw, g.y + c.pivot[1] * g.ih] : null;
    drawOver(key + '-' + nm, g, c, { r: 1 + (c.dz || 0) * f, dx: (c.ox || 0) * f * 0.6 + (c.turn || 0) * f,
      dy: (c.oy || 0) * f * 0.6 + (c.lift || 0) * f, rot: nm === 'near' ? c.nrot : 0, pv, a: c.a });
  });
  return g;
}
```

| 參數 | 上限（超過即露補洞重影） | 用途 |
|---|---|---|
| `turn` | ±70 px（主體細長如橋塔 ±45） | 轉頭、橫移視差 |
| `dz` | 0.12–0.15 | 推近時前景長得比背景快（dolly） |
| `ox/oy` 步伐 | bob 7／11 px，near 自動 ×1.6 | 第一人稱走路 |
| `nrot` | ±0.04 rad，pivot 設在懸掛點 | 纜車／招牌擺盪 |

圖檔副檔名：far＝`.jpg`，mid／near＝`.png`（載入器別寫死 `.jpg`）。

## 2. 物件拆層＋遮擋（`scripts/split_object.py`）

```bash
python3 scripts/split_object.py <vd> comp/img/liziba.jpg --name train \
  --object "0,0.205 0.33,0.358 0.745,0.522 0.745,0.642 0.33,0.478 0,0.352" --occluder "0.738,0.40 1,0.40 1,1 0.738,1"
```

comp：底板 → 物件（沿運動向量位移 `k·V`，k=1 藏身、0 原位）→ 遮擋層。高潮拍 `k` 用 `power4.out` 0.5s 衝出，之後 `sine.out` 續行；衝刺期加 2–3 張低透明拖影；車頭光用 `lighter` 徑向漸層。

$$\text{HoleLaw}: \text{物件移走後的空位} \to \text{切點同一格起即被覆蓋}（\text{HUD 路徑預測線框}／\text{前景}／\text{壓暗}）；\;\text{淡入覆蓋}\Rightarrow\text{露出 0.x 秒糊塊}\Rightarrow\text{QG7 FAIL}$$

把破洞變成戲：賽博／科技片用 HUD「預測路徑」（青色斜紋填充＋流動虛線外框＋掃光），觀眾讀成「它要從這裡出來」，高潮時真物件填滿它。

## 3. 日景夜化（可選，design/ 自寫）

luma 壓暗（γ 1.05–1.6）→ 天空遮罩（亮∧低飽和∨偏藍，越上方權重越高）換深色漸層 → gradient map（深青→洋紅→琥珀）＋保留 35–45% 原色 → Sobel 邊緣加青色霓虹描線。夜景原照只做 split-tone＋飽和，兩派色調差太大時把日景 γ 調低、原色比例調高。
