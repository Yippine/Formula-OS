# procedural 人形：關節表與姿態（驗過的寫法）

> 用途：零素材程式片裡要出現「看得出是人」的剪影時照抄，不必每部重新推關節。出處：`resources/ledgers/cases.ndjson` 的第五波《盤古》。

$$\text{Humanoid} = \text{joints}(pose, o) \to uJ[20] \to \text{sdG}(p)\;（\text{膠囊距離場}）；\;\text{身高}=1\text{（乘 }o.S\text{ 得世界尺寸）}；\;\text{頭高}\approx\tfrac18\text{ 身高}；\;\text{四肢往末端收尖}；\;\text{反照率 }0\text{ 純黑剪影＋輪廓光}$$

## 關節編號（uJ，vec3 × 20）

| 編號 | 部位 | 編號 | 部位 |
|---|---|---|---|
| 0 | 骨盆中心 | 1 | 胸口 |
| 2 | 頸根 | 3 | 頭心 |
| 4、5 | 左右髖 | 6、7 | 左右膝 |
| 8、9 | 左右踝 | 10、11 | 左右腳尖 |
| 12、13 | 左右肩 | 14、15 | 左右肘 |
| 16、17 | 左右腕 | 18、19 | 左右手 |

另有雙眼兩點（`uEyeL`／`uEyeR`），只用來決定臉朝哪裡。

## 姿態參數（弧度）

| 參數 | 意思 |
|---|---|
| `lean` | 軀幹前傾（0 直立、1 約蜷身） |
| `headP` | 頭相對軀幹再低多少（負值＝仰頭） |
| `hipF[左,右]` | 大腿往前抬的角度 |
| `knee[左,右]` | 膝蓋彎多少 |
| `spread[左,右]` | 腿往外張 |
| `armA[左,右]`／`foreA[左,右]` | 上臂／前臂離開「垂下」的角度（3.14＝高舉過頭） |
| `armF[左,右]`／`foreF[左,右]` | 上臂／前臂抬起方向（0＝往側邊、1.57＝往正前方） |

`poseMix(a, b, k)` 在兩個姿態間內插；`o = { S 身高, yaw 朝向, fall 向後倒的角度, root 腳底世界座標, ground 是否自動貼地 }`。

## 距離場（GLSL）

需要 uniform：`vec3 uJ[20]; vec3 uEyeL, uEyeR; float uGS;`（`uGS`＝身高）。先用回傳的 `gc`／`gr`（包圍球心與半徑）做一次球體相交，沒打到就不必算距離場。

```glsl
/* ---- 巨人：膠囊距離場（關節世界座標 uJ，半徑乘身高 uGS） ---- */
float cap(vec3 p, vec3 a, vec3 b, float r){ vec3 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / (dot(ba, ba) + 1e-6), 0., 1.); return length(pa - ba * h) - r; }
float smin(float a, float b, float k){ float h = max(k - abs(a - b), 0.) / k; return min(a, b) - h * h * k * .25; }
float capT(vec3 p, vec3 a, vec3 b, float ra, float rb){ vec3 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / (dot(ba, ba) + 1e-6), 0., 1.); return length(pa - ba * h) - mix(ra, rb, h); }
float sdG(vec3 p){
  float s = uGS, k = .022 * s;
  vec3 mid = mix(uJ[0], uJ[1], .55);
  vec3 hu = normalize(uJ[3] - uJ[2] + 1e-5), fd = normalize((uEyeL + uEyeR) * .5 - uJ[3] + 1e-5), hc = uJ[3];
  float d = capT(p, uJ[0], mid, .058 * s, .055 * s);                                   // 腰
  d = smin(d, capT(p, mid, uJ[1], .064 * s, .078 * s), k);                             // 胸腔（上寬下窄）
  d = smin(d, cap(p, uJ[4], uJ[5], .05 * s), k);                                       // 髖
  d = smin(d, cap(p, uJ[12], uJ[13], .04 * s), k);                                     // 肩
  d = smin(d, cap(p, uJ[1], uJ[2], .028 * s), k * .6);                                 // 頸
  d = smin(d, cap(p, hc - hu * .012 * s, hc + hu * .022 * s, .046 * s), k * .4);       // 顱（頭高約身高 1/8）
  d = smin(d, cap(p, hc + fd * .02 * s - hu * .03 * s, hc + fd * .03 * s - hu * .05 * s, .022 * s), k * .3);   // 下巴
  d = smin(d, capT(p, hc + fd * .04 * s, hc + fd * .062 * s - hu * .016 * s, .012 * s, .008 * s), k * .2);     // 鼻
  d = smin(d, capT(p, uJ[4], uJ[6], .06 * s, .042 * s), k);  d = smin(d, capT(p, uJ[5], uJ[7], .06 * s, .042 * s), k);            // 大腿
  d = smin(d, capT(p, uJ[6], uJ[8], .04 * s, .022 * s), k * .6);  d = smin(d, capT(p, uJ[7], uJ[9], .04 * s, .022 * s), k * .6);  // 小腿
  d = smin(d, capT(p, uJ[8], uJ[10], .022 * s, .01 * s), k * .4); d = smin(d, capT(p, uJ[9], uJ[11], .022 * s, .01 * s), k * .4); // 腳（收尖）
  d = smin(d, capT(p, uJ[12], uJ[14], .042 * s, .03 * s), k * .7); d = smin(d, capT(p, uJ[13], uJ[15], .042 * s, .03 * s), k * .7); // 上臂
  d = smin(d, capT(p, uJ[14], uJ[16], .03 * s, .019 * s), k * .5); d = smin(d, capT(p, uJ[15], uJ[17], .03 * s, .019 * s), k * .5); // 前臂
  d = smin(d, capT(p, uJ[16], uJ[18], .019 * s, .007 * s), k * .3); d = smin(d, capT(p, uJ[17], uJ[19], .019 * s, .007 * s), k * .3); // 手（收尖）
  if (uRough > 0.) d -= uRough * ((fbm(p.xy * .16) - .5) * 1.8 + (vn2(p.xy * .9) - .5) * .3) + uGreen * (vn2(p.xy * 2.4) - .3) * .2;   // 化身：原地長出岩石與草木
  return d;
}
```

## 關節與姿態（JS，t 的純函數）

需要的小工具：`mix(a,b,k)`、`mixv(a,b,k)`（陣列逐項內插）、`add(a,b)`、`sc(v,k)`（向量加法與數乘）。

```js
/* 姿態：局部座標 y 上、z 前、x 左右；身高＝1。回傳 22 點（20 關節＋雙眼）。 */
const POSE = {
  fetal:  { lean: 1.0,  headP: 0.8,  hipF: [2.2, 2.05], knee: [2.5, 2.4],  spread: [0.14, 0.14], armA: [0.75, 0.75], armF: [1.57, 1.57], foreA: [1.5, 1.5],  foreF: [1.57, 1.57] },
  crouch: { lean: 0.55, headP: 0.35, hipF: [1.5, 1.3],  knee: [2.2, 2.0],  spread: [0.45, 0.45], armA: [2.2, 2.2],   armF: [0.9, 0.9],   foreA: [2.9, 2.9],  foreF: [0.9, 0.9] },
  push:   { lean: -0.05, headP: -0.25, hipF: [0.3, 0.1], knee: [0.35, 0.15], spread: [0.42, 0.42], armA: [2.78, 2.78], armF: [0, 0],     foreA: [3.0, 3.0],  foreF: [0, 0] },
  hold:   { lean: -0.02, headP: -0.2, hipF: [0.1, 0.03], knee: [0.12, 0.05], spread: [0.22, 0.22], armA: [2.8, 2.8],  armF: [0, 0],      foreA: [3.02, 3.02], foreF: [0, 0] },
  rest:   { lean: 0.06, headP: 0.38, hipF: [0.05, 0.02], knee: [0.08, 0.04], spread: [0.1, 0.1],  armA: [0.14, 0.14], armF: [0.3, 0.3],  foreA: [0.22, 0.22], foreF: [0.6, 0.6] },
  lie:    { lean: 0.0,  headP: 0.05, hipF: [0.75, 0.12], knee: [1.45, 0.2], spread: [0.05, 0.08], armA: [0.22, 0.2],  armF: [0.2, 0.2],  foreA: [0.32, 0.3],  foreF: [0.4, 0.4] },
};
POSE.kneel = { lean: 0.42, headP: 0.2, hipF: [1.6, -0.15], knee: [2.0, 1.6], spread: [0.1, 0.1], armA: [2.7, 2.7], armF: [1.57, 1.57], foreA: [3.1, 3.1], foreF: [1.57, 1.57] };
POSE.lunge = { lean: 0.2, headP: -0.35, hipF: [0.95, -0.6], knee: [1.15, 0.1], spread: [0.08, 0.08], armA: [2.75, 2.75], armF: [1.57, 1.57], foreA: [2.95, 2.95], foreF: [1.57, 1.57] };
POSE.sag = { lean: 0.3, headP: 0.5, hipF: [0.7, 0.55], knee: [1.3, 1.1], spread: [0.1, 0.1], armA: [0.1, 0.1], armF: [0.3, 0.3], foreA: [0.15, 0.15], foreF: [0.6, 0.6] };
POSE.squat = { lean: 0.12, headP: -0.1, hipF: [0.95, 0.8], knee: [1.6, 1.4], spread: [0.3, 0.3], armA: [3.0, 3.0], armF: [0, 0], foreA: [3.08, 3.08], foreF: [0, 0] };
POSE.stand = { lean: 0.03, headP: -0.2, hipF: [0.12, 0.05], knee: [0.15, 0.06], spread: [0.24, 0.24], armA: [3.0, 3.0], armF: [0, 0], foreA: [3.08, 3.08], foreF: [0, 0] };
function poseMix(a, b, k) { const o = {}; for (const key in a) o[key] = Array.isArray(a[key]) ? mixv(a[key], b[key], k) : mix(a[key], b[key], k); return o; }
function rotX(v, a) { const c = Math.cos(a), s = Math.sin(a); return [v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c]; }
function joints(Pz, o) {   // o: { S, yaw, fall, root:[x,y,z], ground }
  const J = new Array(22);
  const u = rotX([0, 1, 0], Pz.lean);
  J[0] = [0, 0, 0]; J[1] = sc(u, 0.275); J[2] = sc(u, 0.335);
  const hd = rotX([0, 1, 0], Pz.lean + Pz.headP); J[3] = add(J[2], sc(hd, 0.075));
  const fwd = rotX([0, 0, 1], Pz.lean + Pz.headP);
  for (let i = 0; i < 2; i++) {
    const sd = i === 0 ? 1 : -1;
    const hip = [sd * 0.055, 0, 0];
    const p1 = Pz.hipF[i], sp = Pz.spread[i], q = p1 - Pz.knee[i];
    const td = [sd * Math.sin(sp), -Math.cos(p1) * Math.cos(sp), Math.sin(p1) * Math.cos(sp)];
    const kd = [sd * Math.sin(sp), -Math.cos(q) * Math.cos(sp), Math.sin(q) * Math.cos(sp)];
    const knee = add(hip, sc(td, 0.25)), ank = add(knee, sc(kd, 0.25));
    const toe = add(ank, sc([0, Math.sin(q), Math.cos(q)], 0.08));
    J[4 + i] = hip; J[6 + i] = knee; J[8 + i] = ank; J[10 + i] = toe;
    const sh = add(sc(u, 0.285), [sd * 0.13, 0, 0]);
    const a1 = Pz.armA[i], f1a = Pz.armF[i], a2 = Pz.foreA[i], f2a = Pz.foreF[i];
    const ud = rotX([sd * Math.sin(a1) * Math.cos(f1a), -Math.cos(a1), Math.sin(a1) * Math.sin(f1a)], Pz.lean);
    const fd = rotX([sd * Math.sin(a2) * Math.cos(f2a), -Math.cos(a2), Math.sin(a2) * Math.sin(f2a)], Pz.lean);
    const el = add(sh, sc(ud, 0.155)), wr = add(el, sc(fd, 0.15)), ha = add(wr, sc(fd, 0.045));
    J[12 + i] = sh; J[14 + i] = el; J[16 + i] = wr; J[18 + i] = ha;
    J[20 + i] = add(add(J[3], sc(fwd, 0.044)), add([sd * 0.02, 0, 0], sc(hd, 0.005)));
  }
  if (o.ground) { let mn = 1e9; for (let i = 8; i < 12; i++) mn = Math.min(mn, J[i][1]); for (let i = 0; i < 22; i++) J[i] = [J[i][0], J[i][1] + 0.035 - mn, J[i][2]]; }
  const cf = Math.cos(o.fall), sf = Math.sin(o.fall), cy = Math.cos(o.yaw), sy = Math.sin(o.yaw);
  const out = new Float32Array(66); let maxHand = -1e9;
  for (let i = 0; i < 22; i++) {
    let [x, y, z] = J[i];
    const y2 = y * cf + z * sf + 0.075 * sf, z2 = -y * sf + z * cf;         // 向後倒（繞腳踝）
    const xw = x * cy + z2 * sy, zw = -x * sy + z2 * cy;
    out[i * 3] = o.root[0] + o.S * xw; out[i * 3 + 1] = o.root[1] + o.S * y2; out[i * 3 + 2] = o.root[2] + o.S * zw;
    if (i === 18 || i === 19) maxHand = Math.max(maxHand, out[i * 3 + 1]);
  }
  let cx = 0, cyy = 0, cz = 0; for (let i = 0; i < 20; i++) { cx += out[i * 3]; cyy += out[i * 3 + 1]; cz += out[i * 3 + 2]; }
  cx /= 20; cyy /= 20; cz /= 20; let rr = 0;
  for (let i = 0; i < 20; i++) rr = Math.max(rr, Math.hypot(out[i * 3] - cx, out[i * 3 + 1] - cyy, out[i * 3 + 2] - cz));
  return { arr: out.subarray(0, 60), eyeL: [out[60], out[61], out[62]], eyeR: [out[63], out[64], out[65]], gc: [cx, cyy, cz], gr: rr + 0.13 * o.S, maxHand };
}
```

## 常見翻車

| 現象 | 原因 | 修法 |
|---|---|---|
| 像火柴人或玩偶 | 四肢等粗、頭太大 | 用 `capT` 讓四肢往末端收尖；頭高守在身高八分之一 |
| 剪影發灰 | 主體前方的霧把黑洗掉 | 主體前方那段霧另外壓低（骨架的 `fogFront`） |
| 姿勢讀不出來 | 手腳重疊在軀幹的輪廓內 | 攝影機轉到側面或四分之三側；手腳離開軀幹輪廓 |
| 腳浮空或陷地 | 姿態改了但沒貼地 | `o.ground = true` 讓最低的腳點貼到 `root` 高度 |
