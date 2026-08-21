# Hermes MX4 Haptic

[![CI](https://github.com/Vision0220/hermes-mx4-haptic/actions/workflows/ci.yml/badge.svg)](https://github.com/Vision0220/hermes-mx4-haptic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

让 Logitech MX Master 4 在 **Hermes 后台会话完成**或**需要你确认/回答**时，用不同的触觉模式提醒你。

这是一个非官方、Windows-only 的 [Hermes Agent](https://github.com/NousResearch/hermes-agent) unified plugin。它不移动鼠标、不注入键盘、不抢焦点，也不连接任何外部服务。

> [!IMPORTANT]
> 当前硬件支持范围很窄：**Windows 11 + MX Master 4 蓝牙直连（VID `046D` / PID `B042`）**。Bolt 接收器、macOS、Linux 和其他 Logitech 型号尚未支持。HID++ `0x19B0` 属于逆向接口，固件升级后可能失效。

## 效果

| Hermes 事件 | 默认触觉 |
|---|---|
| 后台 session `message.complete` | 单震：任务完成 |
| `clarify.request` | 双震：需要回答 |
| `approval.request` / `sudo.request` / `secret.request` / `mcp.setup.request` | 双震：需要人工处理 |
| 当前正在查看的 session 完成 | 不震，避免打扰 |

插件会按事件与 session 去重，并在后端限流。鼠标离线、触觉关闭或 HID 超时时，只写日志，不阻塞 Hermes，也不会弹出自动通知。

## 安装

### 方式一：Hermes CLI

```bash
hermes plugins install Vision0220/hermes-mx4-haptic --no-enable
hermes plugins doctor mx4-haptic
hermes plugins enable mx4-haptic
```

然后：

1. 重启本地 Hermes Gateway；
2. 打开 Hermes Desktop → **Settings → Plugins**；
3. 启用 **MX4 Haptic Alerts**。

Hermes 的 Python/backend half 与 Desktop half 有两个独立开关，这是官方插件安全边界。仓库被克隆下来后默认不会自动执行。

### 方式二：安装链接

[在 Hermes 中查看并安装](hermes://plugin/install?repo=Vision0220/hermes-mx4-haptic)

该链接只会打开 Hermes 的安装确认界面，不会静默安装或启用。

## 验证

在 Hermes Desktop 的 Command Palette 中依次运行：

- `MX4 Haptic: show device status`
- `MX4 Haptic: test single pulse`
- `MX4 Haptic: test double pulse`

状态命令只返回 `supported / connected / enabled / intensity`，不会返回序列号、蓝牙地址或 HID 路径。

## 工作原理

```text
Hermes Gateway event
        │
        ▼
desktop/plugin.js ── plugin-scoped REST ──► dashboard/plugin_api.py
                                                │
                                                ▼
                                      bounded HID++ driver
                                                │
                                                ▼
                                  MX Master 4 feature 0x19B0
```

- `desktop/plugin.js`：监听 Gateway 事件、判断前后台 session、去重与限流。
- `dashboard/plugin_api.py`：仅暴露插件命名空间下的 `/status` 和 `/buzz`。
- `dashboard/mx4_hid.py`：只匹配指定 VID/PID/usage collection，只接受 `complete` / `attention` 两种模式。
- `dashboard/vendor/`：内置 `hidapi 0.15.0` 的 CPython 3.11 x64 扩展，来源和哈希见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

驱动会动态解析 feature index，读取设备现有的触觉开关和强度，但**不会修改强度或 Options+ 配置**。每次请求只短暂打开 HID 句柄，完成后立即关闭。

## 兼容性

| 环境 | 状态 |
|---|---|
| Windows 11、蓝牙直连 PID `B042` | 已在真实硬件上获得 HID++ ACK |
| CPython 3.11 x64 | 已内置并测试 `hidapi` 扩展 |
| 其他 CPython 版本 | 可运行 `python scripts/refresh_vendor.py` 重新提取兼容扩展，未逐版本实测 |
| Logi Bolt 接收器 | 未支持；接收器设备索引和传输路径不同 |
| macOS / Linux | 未支持 |
| 其他 Logitech 鼠标 | 不匹配，插件不会尝试发送 |

## 安全边界

- Renderer 不能传入任意 HID bytes 或设备路径；
- 只调用 `0x19B0` 的配置读取（function 1）和波形播放（function 4）；
- 不调用配置写入（function 2）；
- 无账号、无遥测、无公网端口、无外部 HTTP 请求；
- 自动事件失败静默降级；手动状态命令才显示结果；
- 详细报告方式见 [SECURITY.md](SECURITY.md)。

## 开发与测试

```bash
python -m unittest discover -s tests -p "test_*.py" -v
node --check desktop/plugin.js
node --test tests/test_desktop_plugin.mjs
hermes plugins doctor .
```

测试使用 fake HID device，不会让真实鼠标震动。最后一条命令检查 Hermes 插件发现、manifest、Python import 与注册契约。

## 禁用与卸载

1. 在 Hermes Desktop → Settings → Plugins 关闭 **MX4 Haptic Alerts**；
2. 运行 `hermes plugins disable mx4-haptic`；
3. 重启 Gateway；
4. 确认不再需要后，运行 `hermes plugins remove mx4-haptic`。

## 资料与致谢

- [Hermes Desktop Plugin SDK](https://hermes-agent.nousresearch.com/docs/developer-guide/desktop-plugin-sdk)
- [Logi Actions SDK — Haptics Overview](https://logitech.github.io/actions-sdk-docs/csharp/haptics/haptics-overview/)
- [OpenLogi — reverse-engineered `0x19B0 hapticFeedback`](https://openlogi.org/en/hidpp/features/x19b0-haptic-feedback)
- [cython-hidapi](https://github.com/trezor/cython-hidapi)

本项目与 Logitech、Logi Options+、Nous Research 均无隶属或官方合作关系。Logitech、Logi、MX Master 与 Options+ 是其各自权利人的商标。

## English summary

An unofficial Windows-only Hermes Desktop plugin that turns background session completion into one MX Master 4 haptic pulse and user-attention events into two pulses. It is currently limited to a Bluetooth-direct MX Master 4 (`046D:B042`), uses a bounded reverse-engineered HID++ `0x19B0` driver, sends no telemetry, and never injects pointer or keyboard input. See the compatibility and security sections before installing.
