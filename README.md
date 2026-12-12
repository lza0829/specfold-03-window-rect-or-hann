# 谱折（specfold）

时域样条频域折演观测底座。端口：观测页 `8600`，控制面 `13600`。

```bash
docker compose down -v
docker compose up -d --build
```

打开 http://127.0.0.1:8600

## 窗权口径（旁瓣台账）

开场窗权口径由 `policies/window_policy.txt` 落盘决定（`rect` / `hann`），
控制面 `POST /api/window/policy {"mode": "hann"}` 可把口径拨到对面，
冷启动后仍跟随同一口径。

- 矩形口径：主峰两侧考核旁瓣须压低在旁瓣误差帽以内；
- 汉窗口径：考核旁瓣须呈现高于矩形帽、且不越汉窗帽的抬升；
- 两档互斥。一直跑矩形窗的既有样条维持原比对规矩，海明窗对照保持原表现。

四档主样本：`lobe16_main`、`lobe32_main`、`lobe_left16`、`lobe_right16`；
双音近邻样本：`near_two_tone32`。旁瓣台账见 `data/fixtures/sidelobe_ledger.txt`。

验证脚本：

```bash
python3 scripts/replay_sidelobe.py --expect FLIP   # 甲套：旁瓣复现 + 成对对调
python3 scripts/replay_two_tone.py                 # 乙套：双音近邻 + 主样本复现
python3 scripts/verify_sidelobe_accept.py          # 两处独立验收条件自检
```
