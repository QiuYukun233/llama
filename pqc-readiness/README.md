# pqc-readiness

只读扫描当前机器，列出哪些加密组件还只用传统算法（RSA / ECDH / ECDSA / EdDSA），需要迁移到后量子密码（ML-KEM、ML-DSA 等 NIST 标准）。

- **只读**：不写文件、不改配置、不安装任何东西。
- **离线**：不发起任何网络连接。
- **不碰密钥**：不打开私钥文件，只输出算法名、位数、有效期和路径。
- **零依赖**：单个 Python 文件，只用标准库，Python 3.8+。

## 直接运行

```sh
python3 scripts/pqc_scan.py                  # 文本报告
python3 scripts/pqc_scan.py --json           # JSON 报告
python3 scripts/pqc_scan.py --path /srv/tls  # 额外指定证书目录或文件，可重复
python3 scripts/pqc_scan.py --gpg            # 同时统计 GnuPG 公钥算法
```

报告默认隐藏主机名，并把家目录显示为 `~`。需要主机名时加 `--show-host`。

## 作为 Claude Code skill 使用

把整个 `pqc-readiness/` 目录复制到 `~/.claude/skills/`（个人）或项目的 `.claude/skills/`（团队共享），然后对 Claude 说“检查这台机器的 PQC 迁移准备情况”。Claude 会运行脚本并用你的语言解读结果。

## 检查内容

| 范围 | 看什么 |
|---|---|
| OpenSSL | 版本是否支持 ML-KEM（3.5+），`openssl.cnf` 是否把 Groups 固定为传统曲线 |
| OpenSSH | 客户端和 sshd 是否启用并优先使用后量子混合密钥交换；主机密钥、用户公钥、`authorized_keys` 的算法 |
| TLS 服务器 | nginx / Apache 是否启用 TLS 1.3，曲线列表是否排除了 ML-KEM 混合组 |
| 证书 | 配置里引用的证书、Let's Encrypt、`--path` 指定位置；Windows 上读证书存储 |
| 运行时 | Python、Java、Go、Node.js 的 TLS 栈是否支持 ML-KEM |
| 其他 | RHEL 系 crypto-policies、VPN 配置是否存在（只报告存在，不打开） |

## 结果分级

| 级别 | 含义 |
|---|---|
| HIGH | 密钥交换或加密仍是纯传统算法。今天被截获的流量将来可被解密，优先迁移 |
| MEDIUM | 传统签名和身份（证书、SSH 密钥）。先登记、做计划 |
| REVIEW | 脚本发现了但无法自动判断，需要人工确认 |
| OK | 已支持或已在使用后量子（混合）算法 |
| INFO | 背景信息 |

## 局限

- 只看本机，不探测远程服务器实际协商的算法。
- 不扫描应用源码里的加密调用，也不看硬件设备、HSM 和已经加密存储的数据。
- 不加 root 运行时，sshd 的结果来自配置文件，不是 `sshd -T` 的生效值。
- Linux 上测试过；macOS 和 Windows 分支尚未实机验证。
- 版本门槛（OpenSSL 3.5、OpenSSH 9.9、Go 1.24、JDK 24/27）写在脚本里，发行版回移补丁的情况可能判断不准。

在公司设备上批量运行前，请先确认符合所在部门的信息安全规定。
