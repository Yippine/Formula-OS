---
title: "LoopHoldLaw：AI 短片填滿長鏡頭"
persona: fos
source: "案例見 resources/ledgers/cases.ndjson（law=LoopHoldLaw／ReverseSafeLaw）"
enforced_by: "video-create/scripts/fos-motion.js FOS.loopClip；video-create/assets/v6-kit/clip-plan.js；video-shot-template/scripts/clip_loop.py check|seam"
---
# loop-hold

$$\text{fill}(clip,\,span)=\begin{cases}src=t\bmod dur & \text{seam}(clip)\le6\;(\texttt{flf-loop}｜\texttt{loop}｜\texttt{xfade}_{env}｜\texttt{pingpong}_{sym})\\[2pt]\big[\text{play}(dur)\to\text{hold}_{末格}(1.5\text{s},\;zoom\nearrow1.012,\;\text{ease-out})\to\text{dissolve}_{首格}(0.4\text{s})\big]^{k\le3} & \text{否則}\;(\texttt{clip:hold})\end{cases}$$

$$\neg\,\text{replay}(\text{非無縫})；\;\neg\,\text{半途重播}（span\text{ 放不下一輪就停到切鏡}）；\;\neg\,\min(\text{幀},\text{末幀})\text{ 夾住}；\;\neg\,\text{切回同一張來源圖}$$

$$\text{hold}^{*}=1.5\text{ s}\in[1.2,\,2.0]:\;<1\text{ s}\Rightarrow\text{像卡頓}；\;>2\text{–}2.5\text{ s}\Rightarrow\text{像當機}；\;\tfrac{play}{hold}\ge2；\;play+hold\le5\text{ s}\;(\text{WCAG 2.2.2})$$

## ReverseSafeLaw（261122 i156；W2 W3 W5）

$$\text{order}(clip)=\underbrace{\texttt{flf-loop}}_{\text{新生成恆首選（跳舞、落葉漂也做首尾同格）}}\succ\underbrace{\texttt{pingpong}\mid causal{:}false}_{\text{已生成、不想重生、動作無因果方向}}\succ\underbrace{\texttt{hold}}_{\text{其餘}}$$

$$\texttt{pingpong}:\;src(t)=\text{tri}_{2dur}(t)\;\text{且}\;|\dot{src}|=1（\text{同一段影格反序、與正播同速}）；\;\text{折返點}\pm0.15\text{ s 拋物線減速}\;(\dot{src}\to0\text{ 連續})；\;\neg\text{跳格}\wedge\neg\text{快退}$$

$$\text{pingpong}\Leftarrow causal{:}false（\text{理由}）\wedge\neg\text{因果動作}\{\text{倒水、泡咖啡、落下、走路前進、寫字、點火、打破、煙上升……}\}；\;\text{倒放}\notin\texttt{pingpong}\Rightarrow\text{FAIL}$$

- `hold` 的停格「不是不動」：預設緩慢放大（`push`=0.012）；W2「緩慢放大或縮小」→ 合成頁 `FOS.loopClip` 可傳 `push`<0 緩慢拉遠（v6 kit 固定放大）；停滿 1.5 s 才溶回重播，禁停格未滿就倒退或重播。
- 實作同式三處：`clip_loop.plan(mode='pingpong')`／`FOS.loopClip({mode:'pingpong'})`（fos-motion 1.6）／v6 `CLIPPLAN.planClip`；`clip_loop.py check` 擋未標 `causal:false（理由）`、含因果動作、或寫了倒放卻不是 `pingpong`。
