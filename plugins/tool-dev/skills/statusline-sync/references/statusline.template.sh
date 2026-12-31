#!/bin/bash

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

# Read JSON input
input=$(cat)

# Extract current working directory + project root from JSON (official fields; project-agnostic)
current_dir=$(echo "$input" | jq -r '.workspace.current_dir // empty')
project_root=$(echo "$input" | jq -r '.workspace.project_dir // empty')
[[ -z "$current_dir" ]] && current_dir="$PWD"
[[ -z "$project_root" ]] && project_root="$current_dir"

# Navigate to the directory to get git information
cd "$current_dir" 2>/dev/null || cd "$project_root" 2>/dev/null || cd "$HOME"

# Get relative path from project root
if [[ "$current_dir" == "$project_root"* ]]; then
    relative_path="${current_dir#$project_root}"
    if [[ -z "$relative_path" ]]; then
        relative_path="/"
    fi
else
    relative_path="$current_dir"
fi

# Get current git branch
git_branch=$(git branch --show-current 2>/dev/null || echo "no-branch")

# Get unstaged files count
unstaged_count=$(git diff --name-only 2>/dev/null | wc -l | tr -d ' ')

# Get staged files count
staged_count=$(git diff --cached --name-only 2>/dev/null | wc -l | tr -d ' ')

# Extract model display name
model_name=$(echo "$input" | jq -r '.model.display_name // "?"')

# Calculate context usage from current_usage
context_window_size=$(echo "$input" | jq -r '.context_window.context_window_size // 200000' 2>/dev/null)
input_tokens=$(echo "$input" | jq -r '.context_window.current_usage.input_tokens // 0' 2>/dev/null)
cache_creation=$(echo "$input" | jq -r '.context_window.current_usage.cache_creation_input_tokens // 0' 2>/dev/null)
cache_read=$(echo "$input" | jq -r '.context_window.current_usage.cache_read_input_tokens // 0' 2>/dev/null)

# Calculate current context usage (excluding output_tokens as per community best practices)
current_tokens=$((input_tokens + cache_creation + cache_read))

# Calculate percentage
if [[ $context_window_size -gt 0 && $current_tokens -gt 0 ]]; then
    context_percent=$((current_tokens * 100 / context_window_size))
    context_usage="${model_name} ${context_percent}%"
else
    context_usage="${model_name} --"
fi

# Session 預算快照：供 session_budget.py / h3 讀取（任何失敗都不影響顯示）
if [[ -f "$script_dir/statusline-state-paths.py" ]]; then
    state_dir=$(python3 -B "$script_dir/statusline-state-paths.py" account 2>/dev/null) || state_dir=
else
    state_dir=$(python3 -B "$script_dir/../scripts/quota_status.py" --state-dir 2>/dev/null) || state_dir=
fi
{
    ctx_sid=$(echo "$input" | jq -r '.session_id // empty' 2>/dev/null)
    if [[ -n "$state_dir" && -n "$ctx_sid" && -n "${context_percent:-}" ]]; then
        ctx_model=$(echo "$input" | jq -r '.model.id // .model.display_name // "?"' 2>/dev/null)
        ctx_dir="$state_dir"
        mkdir -p "$ctx_dir"
        ctx_tmp="$ctx_dir/.ctx-${ctx_sid}.$$.tmp"
        jq -n --arg sid "$ctx_sid" --argjson used "$context_percent" --arg model "$ctx_model" --argjson ts "$(date +%s)" \
            '{session_id:$sid, used_percentage:$used, model:$model, ts:$ts}' > "$ctx_tmp" \
            && mv -f "$ctx_tmp" "$ctx_dir/ctx-${ctx_sid}.json"
    fi
} 2>/dev/null || true

# 帳號額度快照：供 scripts/quota_status.py 讀取（任何失敗都不影響顯示）
# 閒置窗重畫會重送舊的 rate_limits，故只在該窗 total_api_duration_ms 變大（真的收到新回應）時採用；首見的窗只登記
if [[ -n "$state_dir" ]]; then
{
    q_dir="$state_dir"
    q_file="$q_dir/quota.json"
    q_filter='
      . as $in | ($old[0] // {}) as $o | (now|floor) as $now
      | ($in.session_id // "") as $sid | ($in.cost.total_api_duration_ms // 0) as $api
      | ($o.seen[$sid].api_ms) as $prev
      | if $sid == "" or $in.rate_limits == null or $prev == $api then empty else
          (($o.seen // {}) | with_entries(select(.value.ts > $now - 86400)) | .[$sid] = {api_ms:$api, ts:$now}) as $seen
          | if $prev == null or $api < $prev then $o + {seen:$seen} else
              (reduce ("five_hour","seven_day") as $k ($o + {seen:$seen};
                $in.rate_limits[$k] as $n | .[$k] as $c
                | if ($n.used_percentage|type) != "number" or ($n.resets_at|type) != "number" or $n.resets_at <= $now then .
                  elif $c != null and $c.resets_at == $n.resets_at and $n.used_percentage < $c.used_percentage
                       and $n.used_percentage > $c.used_percentage - 3 then .[$k].ts = $now
                  else .[$k] = {used_percentage:$n.used_percentage, resets_at:$n.resets_at, ts:$now} end))
              | reduce ("five_hour","seven_day") as $k (.;
                  .[$k] as $c | (.samples[$k] // []) as $s
                  | if $c == null or $c.ts != $now then .
                    elif ($s|length) > 0 and $s[-1][2] == $c.resets_at and $now - $s[-1][0] < 300 then .
                    else .samples[$k] = (($s | map(select(.[0] > $now - 90000))) + [[$now, $c.used_percentage, $c.resets_at]]) end)
            end
        end'
    q_update() {
        local old="$q_file" tmp="$q_dir/.quota.$$.tmp"
        jq -e . "$q_file" >/dev/null 2>&1 || old=/dev/null
        echo "$input" | jq -c --slurpfile old "$old" "$q_filter" > "$tmp" && [[ -s "$tmp" ]] && mv -f "$tmp" "$q_file"
        rm -f "$tmp"
    }
    mkdir -p "$q_dir"
    if command -v flock >/dev/null 2>&1; then
        ( flock -w 1 9 && q_update ) 9>"$q_dir/.quota.lock"
    else
        q_update
    fi
} >/dev/null 2>&1 || true
fi

# Field length limits
MAX_PATH=20
MAX_BRANCH=15

# Truncate path if needed
if [[ ${#relative_path} -gt $MAX_PATH ]]; then
    display_path="${relative_path:0:$MAX_PATH}"
else
    display_path="$relative_path"
fi

# Truncate branch if needed
if [[ ${#git_branch} -gt $MAX_BRANCH ]]; then
    display_branch="${git_branch:0:$MAX_BRANCH}"
else
    display_branch="$git_branch"
fi

# Format: "path | branch | unstaged | staged | context"
# Output with colors
printf "\033[93m%s\033[0m | \033[95m%s\033[0m | \033[94m%s\033[0m | \033[96m%s\033[0m | \033[91m%s\033[0m" \
    "$display_path" \
    "$display_branch" \
    "$unstaged_count" \
    "$staged_count" \
    "$context_usage"
