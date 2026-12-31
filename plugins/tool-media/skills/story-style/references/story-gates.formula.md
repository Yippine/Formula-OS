---
title: "故事片四閘（OpenGate／KeyClipGate／PlotChannelLaw／FictionChatLaw）"
persona: fos
source: "使用者回饋"
enforced_by: story-style/scripts/story_audit.py
---
# story-gates

$$\text{OpenGate}:\;\text{首幕}\in\{\texttt{clip},\text{片名}\}\;\wedge\;t_{片名}\le20\text{ s}\;\wedge\;\neg\exists\,\text{虛構聲明}\in\text{故事段}$$

$$\text{KeyClipGate}:\;\#clip\ge4\;\wedge\;clip\cap\text{開場}\ne\varnothing\;\wedge\;\text{高潮}\subset clip\;\wedge\;\text{fill}=\text{LoopHoldLaw}$$

$$\text{PlotChannelLaw}:\;ch=\texttt{ai-brain}\iff\text{plot\_ai}；\;\text{else}\;\texttt{mind-science}；\;ch_{endcard}=ch_{fiction\text{-}chat}$$

$$\text{FictionChatLaw}:\;\text{故事}\to\text{靜}\ge3\text{s}\to[\text{虛構}\succ\text{感受}\succ\text{real\_bits?}]_{\le15\text{s}}\to\text{收尾卡}；\;\neg\{\text{使用者層禁提清單}\}；\;\text{主角可用本人名，情節一律虛構}$$

$$\text{排查}:\;\forall\,\text{故事片}\;d:\;\texttt{story\_audit.py}\;d\to\text{FAIL 清單}\to\text{重渲時逐項修}$$
