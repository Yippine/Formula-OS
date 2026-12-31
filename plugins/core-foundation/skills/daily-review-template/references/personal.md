# {label}・早上計畫覆盤　{date}

> 狀態：{status}｜來源：使用者 261110 使用者回饋｜100 分以上照原深度，主線只排先後、只提醒不硬擋

## 一、昨天
### 做完了
{done}
### 沒做完（逐項問：延續／放棄）
{undone}

## 二、今天行事曆（當日＋往後幾天到期）
{events}

## 三、今天主線三件（依 on-track.json 層級）
{items_main}

## 四、生活待辦（今天收掉）
{items_life}

## 五、今晚守門（到點提醒；勾完成才解除）
{guards}

## 六、教練一句
{coach}

> 寫回帳本：`daily_plan.py init personal --item 'id|標題|層|到期|出處' … [--guard JSON] [--drop id,…]`；做完一件 `daily_plan.py done personal {id}`。
