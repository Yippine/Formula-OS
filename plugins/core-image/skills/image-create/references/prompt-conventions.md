# image-create 兩套 prompt 慣例（軸2 SSOT）

$$\text{Convention}(model) = \begin{cases} \text{NL 自然語言（無負向）} & model \in \{\text{Z-Image, Qwen-Image, FLUX}\} \\ \text{tag 系（含負向模板）} & model \in \{\text{Illustrious, SDXL 系 checkpoint}\} \end{cases}$$

## 一、自然語言系（Z-Image 預設；Gemini 線已禁用，下列 Gemini 專屬項僅留歷史）

- Z-Image：prompt 用英文完整句，恆加 `no text, no letters`；負向由模板歸零，不填。
- Z-Image 背影構圖：Z-Image Turbo 對「seen from behind」不敏感，用「back view, he is facing away from the camera, we see the back of his head and jacket」一次可成。
- Z-Image 角色一致性：寫可量測特徵＋否定句（髮長最容易漂：hair cut above the ears so both ears are fully visible, no long hair）；跨 seed 拼對照表挑。
- Z-Image 否定句限制：「no colored ornaments」這類否定對 Z-Image 常無效；需單一色調的道具改生成後局部改色（亮且高彩度、非目標色相的像素轉到目標色相）。

- 完整句子描述場景/主體/風格/光線/構圖；**無 negative prompt 欄位**（不要的東西用「without …」句內表達）。
- 文字渲染需求可入 prompt（Gemini 文字能力可用）——但 **deck 用途恆剝除**（文字歸排版層）。
- 參考圖：`--ref` 最多 14 張（NB Pro）；deck=風格參考包（style-ref ≤5 + 第一頁定版圖）恆夾帶同一包。
- 中文 prompt 原生可用；精細控制建議英文。

## 二、tag 系（ComfyUI/Illustrious 線）

- **正向模板**：`masterpiece, best quality, very aesthetic` 品質前綴（已內建於 template，勿重複）＋ Danbooru tag 逗號串（主體→特徵→服裝→場景→光線）。
- **負向模板**（已內建）：`worst quality, low quality, lowres, bad anatomy, bad hands, extra digits, watermark, signature, text, jpeg artifacts`。
- 加權語法：`(tag:1.2)` 增強、`(tag:0.8)` 減弱。
- **人物控制**：動漫底模預設偏出人物；純風景/物件圖須加 `no humans` tag（deck template 已內建，card 需手動）。
- 解析度：SDXL 系總像素 ~1024²；直式 832x1216、橫式 1216x832、16:9 用 1344x768。
- 實測參數基準：steps 28 / cfg 6.0-6.5 / euler_ancestral / normal。

## 三、deck 用途特別律（v1.1）

- **文字恆不進生圖**：prompt 中 text/typography/label/字樣需求自動剝除，提示「文字由排版層負責」。
- 風格一致：整副 deck 共用同一 `{STYLE_TAGS}`（本機線）或同一風格參考包（Gemini 線）；只變更每頁 `{CONTENT_TAGS}`。

## 四、人物身形律 BodyGuardLaw（261107 第 4 輪 QG7 S-7）

- 正向提示含背心／無袖／露肩／細肩帶（tank top、sleeveless、off-shoulder、camisole）→ `comfyui_generate.py` 自動補 `slender arms, not muscular`，負向補 `muscular arms, bulky shoulders`；已寫就不重複。
- 理由：背心幀手臂與肩線易比參考身形壯，碰到 T4 評估閘「身材不可明顯比參考照壯」邊界。
- 本人照編輯（T4，Qwen-Image-Edit）同律：交付前把 `qa/t4-eval.jpg` 給使用者親眼判定。
