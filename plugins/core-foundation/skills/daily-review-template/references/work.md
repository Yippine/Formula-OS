# {label}・早上計畫覆盤　{date}

> 狀態：{status}｜來源：使用者 261110 使用者回饋｜達標就交付；DeadlineFirst：依行事曆期限排，期限前不插隊做優化

## 一、昨天
### 交出去的
{done}
### 沒交的（逐項問：延續／放棄；放棄不算失敗，60 分就收）
{undone}

## 二、今天行事曆（當日＋明天期限）
{events}

## 三、今天主線三件（依期限，最早到期的排第一）
{items_main}

## 四、其他待辦（非期限，能不做就不做）
{items_life}

## 五、今晚守門（到點提醒；勾完成才解除）
{guards}

## 六、教練一句
{coach}

> 寫回帳本：`daily_plan.py init work --item 'id|標題|層|到期|出處' … [--guard JSON] [--drop id,…]`；交出一件 `daily_plan.py done work {id}`。
