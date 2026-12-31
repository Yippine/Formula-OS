// readable-autoformat（Orca 外掛背景程式）：編輯畫面拿不到檔案系統，排版轉呼叫 text_to_readable.py --editor-rpc。
// target.json 由 build_orca.py 寫入：Windows 版 Orca → wsl.exe -d {distro} -e python3 …；原生 Linux／macOS → python3 …。
import { spawn } from 'node:child_process'
import { readFileSync } from 'node:fs'

const { command } = JSON.parse(readFileSync(new URL('./target.json', import.meta.url), 'utf8'))
const TIMEOUT_MS = 15000 // WSL 冷啟動可達數秒

export function rpc(request, signal, cmd = command) {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd[0], cmd.slice(1), { windowsHide: true, signal, timeout: TIMEOUT_MS })
    const out = []
    let err = ''
    p.stdout.on('data', (d) => out.push(d)) // 收齊再解碼：多位元組字不會被切斷
    p.stderr.on('data', (d) => (err += d))
    p.stdin.on('error', () => {})
    p.on('error', reject)
    p.on('close', (code) => {
      try {
        if (code !== 0) throw new Error(`exit ${code}`)
        resolve(JSON.parse(Buffer.concat(out).toString('utf8')))
      } catch (e) {
        reject(new Error(`text_to_readable.py：${e.message} ${err.slice(-300)}`))
      }
    })
    p.stdin.end(JSON.stringify(request))
  })
}

export default function activate(orca) {
  orca.panels.handle('readable', async (input, { signal }) => {
    try {
      return await rpc(input ?? {}, signal)
    } catch (e) {
      orca.log(String(e.message))
      throw e
    }
  })
}
