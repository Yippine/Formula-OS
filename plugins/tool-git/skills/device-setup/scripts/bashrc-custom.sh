# === device-setup ===
# 多人憑證（claude／gh／agy／gws 依目錄選帳號）不在此區塊：由 account-route-setup 另裝 marker 區塊（# >>> account-route:* >>>），兩處不重複維護。
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac   # 已在就不再前置（免蓋過 ~/.local/acct-bin）
# === device-setup:end ===
