#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 GitHub Releases 自动生成 FnDepot 外部应用源 V2 的 fnpack.json。

数据源：
  - wangbujiangwude/oesp-fanctl   （OESP 风扇助手，仅 arm 包）
  - wangbujiangwude/ipsense-fnos  （IP 动态感知，all / x86 / arm 三包）
  - wangbujiangwude/wb2api-panel-fnos （WorkBuddy2API 面板，仅 arm 包）
  - wangbujiangwude/zram-manager-fnos （内存压缩，all 包，ARM64 / x86_64 通用）
  - wangbujiangwude/oes-g12b-hwaccel-oesp （OESP 编解码加速，仅 arm 包）

版本号取自 FPK 文件名（与 FPK manifest 内的 version 保持一致），
sha256 / size 直接取 GitHub Release asset 的 digest / size，不手工填写。

约定（2026-11-25 起）：
  - 简介只写中文基础字段，不提供 i18n.en-US 覆盖。V2 回退顺序里 en-US
    排在基础字段之前，只要存在 en-US，中文环境下客户端也会显示英文。
  - 默认保留全部历史版本；只要最新版本用 --latest-only。
  - 每个应用固定配 2 张预览图（真实软件界面），放在 assets/preview/。

用法：
  python scripts/build_source.py                  # 生成全部历史版本（默认）
  python scripts/build_source.py --latest-only   # 每个应用只保留最新版本
  python scripts/build_source.py --dry-run       # 只打印统计，不写文件
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "fnpack.json"

OWNER = "wangbujiangwude"
API = "https://api.github.com/repos/{owner}/{repo}/releases?per_page=100"

SOURCE_INFO = {
    "name": "老汪的飞牛应用源",
    "author": "老汪不讲武德",
    "homepage": "https://github.com/wangbujiangwude",
    "description": "OESP 风扇助手、IP 动态感知、WorkBuddy2API 面板、内存压缩与 OESP 编解码加速的 FnDepot 外部应用源（V2）",
    # 不提供 i18n：让所有语言环境都回退到中文基础字段
}

# 应用静态元数据。releases 由脚本从 GitHub Releases 自动生成。
APPS = {
    "oesp-fanctl": {
        "repo": "oesp-fanctl",
        "display_name": "OESP风扇助手",
        "desc": (
            "专为 OES Plus（Amlogic S922X）刷飞牛 fnOS 打造的智能温控风扇管理工具："
            "GPIO 直控、安装即用，自动从设备树读取风扇引脚并接管系统自带风扇服务。<br><br>"
            "支持自动温控 / 常开 / 常关三种模式、启停延迟与温度中位数滤波、"
            "硬盘温度监控开关、12 小时温度曲线与网页在线调参。<br><br>"
            "⚠️ 仅适用于 OES Plus（ARM64），其它机型请勿安装。"
        ),
        "platform": ["arm"],
        "categories": ["系统工具", "硬件驱动"],
        "icon_url": "./assets/oesp-fanctl.png",
        "preview_urls": [
            "./assets/preview/oesp-fanctl-1.png",
            "./assets/preview/oesp-fanctl-2.png",
        ],
        "readme_url": f"https://raw.githubusercontent.com/{OWNER}/oesp-fanctl/main/README.md",
        "bug_report_url": f"https://github.com/{OWNER}/oesp-fanctl/issues",
        "maintainer": "老汪不讲武德",
        "maintainer_url": f"https://github.com/{OWNER}/oesp-fanctl",
        "distributor": "老汪不讲武德",
        "distributor_url": "https://mp.weixin.qq.com/s/84uib8c63WJFSbnMQF7JOg",
        "run_as": "package",
        "install_type": "root",
        "is_docker": False,
        "service_port": "",
        # 不提供 i18n.en-US，避免中文环境下客户端命中英文文案
    },
    "ipsense": {
        "repo": "ipsense-fnos",
        "display_name": "IP 动态感知",
        "desc": (
            "把飞牛 NAS 的 6 类访问与扫描日志收成一张能点的地图：本机 SSH、Web、"
            "fnOS 登录审计、路由器 syslog、端口敲门与敲门网关日志。<br><br>"
            "提供境内 / 境外双地图、IP 来源画像（4 票归属裁决）、五张分析卡，"
            "以及可直接交给 AI 的 Markdown 汇总日志；x86 / ARM64 通用。<br><br>"
            "<b>只观测、不封禁、不改防火墙、不自动处置</b>；处置完全交给外部 agent 的「提交单」。<br>"
            "企鹅群：1132993836"
        ),
        "platform": ["all"],
        "categories": ["系统工具"],
        "icon_url": "./assets/ipsense.png",
        "preview_urls": [
            "./assets/preview/ipsense-1.png",
            "./assets/preview/ipsense-2.png",
        ],
        "readme_url": f"https://raw.githubusercontent.com/{OWNER}/ipsense-fnos/main/README.md",
        "bug_report_url": f"https://github.com/{OWNER}/ipsense-fnos/issues",
        "maintainer": "老汪不讲武德",
        "maintainer_url": "https://ipsense.de5.net",
        "distributor": "老汪不讲武德",
        "distributor_url": "https://space.bilibili.com/493481214",
        "run_as": "package",
        "install_type": "root",
        "is_docker": False,
        "service_port": "",
        # FPK manifest: os_min_version = 1.1.8
        "os_min_version": "1.1.8",
        # 不提供 i18n.en-US，避免中文环境下客户端命中英文文案
    },
    "wb2api-panel": {
        "repo": "wb2api-panel-fnos",
        "display_name": "WorkBuddy2API 面板",
        "desc": (
            "把 WorkBuddy 账号变成 OpenAI 兼容 API 的多账号网关：官方 ARM64 单文件二进制原样内置，"
            "飞牛桌面点开即用，无需 Docker。<br><br>"
            "面板走飞牛统一网关，不占用 HTTP 端口；API 同时监听 TCP 7863，"
            "Claude Code 等客户端可直接连 NAS 的 7863 端口。<br><br>"
            "<b>仅适用于 ARM64 飞牛 NAS</b>；账号与配置落在独立数据目录，卸载升级不丢。"
        ),
        "platform": ["arm"],
        "categories": ["AI赋能", "编程开发"],
        "icon_url": "./assets/wb2api-panel.png",
        "preview_urls": [
            "./assets/preview/wb2api-panel-1.png",
            "./assets/preview/wb2api-panel-2.png",
        ],
        "readme_url": f"https://raw.githubusercontent.com/{OWNER}/wb2api-panel-fnos/main/README.md",
        "bug_report_url": f"https://github.com/{OWNER}/wb2api-panel-fnos/issues",
        "maintainer": "yreidev",
        "maintainer_url": "https://github.com/yreidev/workbuddy2api-panel",
        "distributor": "老汪不讲武德",
        "distributor_url": f"https://github.com/{OWNER}/wb2api-panel-fnos",
        "run_as": "package",
        "install_type": "root",
        "is_docker": False,
        "service_port": "",
        # FPK manifest: os_min_version = 1.1.8 / platform = arm
        "os_min_version": "1.1.8",
        # 不提供 i18n.en-US，避免中文环境下客户端命中英文文案
    },
    "zram-manager": {
        "repo": "zram-manager-fnos",
        "display_name": "内存压缩",
        "desc": (
            "给飞牛 NAS 用的图形化内存压缩与三级存储（zram + 磁盘 swapfile）管理应用："
            "支持「仅内存」「内存 + 磁盘后备」「仅磁盘」三种模式，一键开启 / 关闭，"
            "可调压缩大小、算法与 zstd 等级，自动开机自启。<br>"
            "内存优先时 zswap(zstd) → zram → 磁盘 swapfile 三级依次兜底；"
            "仅磁盘模式可关闭 zswap，换出页直写硬盘几乎不占内存（适合 SSD 寿命充足、内存很小的用户）。<br>"
            "压缩比与已节省内存合并 zswap 与 zram 真实数据统计；支持 zstd / lz4 等内核算法，"
            "zstd 支持压缩等级（默认 3 / 高压缩 9 / 更高 15 / 极限 19）。<br>"
            "更改大小、切换模式或关闭前评估内存余量，不足时拦截并提示二次确认，避免把 NAS 拖进 OOM；"
            "磁盘 swapfile 至少预留 10 GB 安全空间。<br>"
            "运行趋势曲线（1 小时～7 天）与交换区 ≥90% 满载提示；告警推送到企业微信 / 飞书 / 钉钉 / ntfy / Bark；"
            "一键健康诊断与报告复制；磁盘 swapfile 可自选存储卷；删除支持覆写擦除。<br>"
            "高级设置：可调 swappiness 与 zswap 池上限 / 接受阈值 / 压缩算法（重启自动重放），"
            "以及实验性 zram 回写（冷页回写到磁盘后备文件，支持立即回写一次）。<br>"
            "新增第二个磁盘 swapfile 多卷并行、进程 Swap 排行、配置快照与一键回滚、"
            "告警恢复通知 / 每日摘要 / 静默时段、自动调优建议、配置导出导入、"
            "API Token + Prometheus 指标导出与 SSE 实时推送。<br>"
            "<b>x86_64 与 ARM64 飞牛 NAS 通用</b>（纯脚本实现），需 fnOS 1.1.8 及以上。<br>"
            "企鹅群：1132993836　微信公众号：老汪巨靠谱<br><br>"
            'GitHub：<a href="https://github.com/wangbujiangwude/zram-manager-fnos" target="_blank">'
            "wangbujiangwude/zram-manager-fnos</a><br>"
            '哔哩哔哩：<a href="https://space.bilibili.com/493481214" target="_blank">'
            "space.bilibili.com/493481214</a><br>"
            '<img src="https://raw.githubusercontent.com/wangbujiangwude/zram-manager-fnos/main/docs/wechat-qr.png" '
            'alt="微信公众号 · 老汪巨靠谱" width="720" height="263">'
        ),
        "platform": ["all"],
        "categories": ["系统工具"],
        "icon_url": "./assets/zram-manager.png",
        "preview_urls": [
            "./assets/preview/zram-manager-1.png",
            "./assets/preview/zram-manager-2.png",
        ],
        "readme_url": f"https://raw.githubusercontent.com/{OWNER}/zram-manager-fnos/main/README.md",
        "bug_report_url": f"https://github.com/{OWNER}/zram-manager-fnos/issues",
        "maintainer": "老汪不讲武德",
        "maintainer_url": f"https://github.com/{OWNER}/zram-manager-fnos",
        "distributor": "老汪不讲武德",
        "distributor_url": "https://space.bilibili.com/493481214",
        "run_as": "package",
        "install_type": "root",
        "is_docker": False,
        "service_port": "",
        # FPK manifest: os_min_version = 1.1.8 / platform = all
        "os_min_version": "1.1.8",
    },
    "oes.g12b-hwaccel-oesp": {
        "repo": "oes-g12b-hwaccel-oesp",
        "display_name": "OESP 编解码加速",
        "desc": (
            'OES Plus（S922X/G12B）专用精简合并包：以 OES-P-hwaccel v6.3.4 为基础，合并 oes.g12b-codec-driver v1.0.0 的实测链路，去除全部 NPU 载荷与 OpenCL 运行时。① 厂商闭源 VPU 解码 /dev/video26 + HCODEC 硬编 /dev/video0 + 编码能力节点 /dev/amvenc_avc + Mali-G52 /dev/mali0；② 补丁 DTB 注入编码节点（改前备份、独立回滚、不自动重启）；③ 六个开机兜底服务（含 Wave420L 编码器上电链）与 gpu.enable 防复位；④ CoreELEC Mali r44p0 Vulkan ICD、编码桥接垫片与 mediasrv drop-in；⑤ LD_PRELOAD 六库修复链自带，不再强依赖基础包。按能力探测放行、按内核版本选 ko 并校验 vermagic，不与已装基础包/增强包互相覆盖。⑥ 前端 GPU/VPU 对半环注入随包自带：安装期备料、开机在 trim_nginx 之前铺设，重启/升级不丢圈圈。⑦ 1.1.16 同步上游 v6.3.7：oes_hwdec_inject.so v27（8bit H.264/HEVC 注入层，无 B 帧硬解、检测到 B 帧自动降级软解+硬编，默认 OES_HWDEC_INJECT=1）与 oes_hwenc_redirect.so（libx264→h264_v4l2m2m 硬编重定向）加入 LD_PRELOAD 链；开机 gpu.enable 自愈改 JSON 解析并回读日志；硬件全通检测新增「飞牛应用适配（影视/相册）」组。⑧ 1.1.17 状态面板前端重写为蓝白紫简约圆润风格，移除版本检查与 GitHub 更新提示（含 /api/update/check 接口），定位为纯粹的运行状态监视器。⑨ 1.1.18 默认启用 GPU Vulkan 缩放（720p 转码 GPU 真实占用 44~49%，CPU 明显下降）：开机 oes-gpu-boot 加载 mali_kbase 后锁频 285MHz（禁 GPU 忙时 DVFS 切频，切频会触发 GPU fault 0x51 并整机挂死），锁频后由 oes-gpu-warmup 做一次最小 Vulkan compute 预热（规避冷启动首次提交 DEVICE_LOST / 结果丢失），mediasrv 通过 05-oes-gpu-order.conf 排在 GPU 初始化之后；oes-gpu-vulkan.sh off 可一键回滚到 OES_NOVULKAN=1（CPU swscale），升级保留用户回滚选择。⑩ 1.1.19 修复转码偶发失败后编码守护卡死导致「GPU 繁忙」：新增 oes-vencd-guard 看门狗（timer 每 5 秒查 /proc/<pid>/wchan，futex_do_wait 连续 2 次或单元停在 deactivating/failed 即 kill -9 并重启 oes-vencd 与 mediasrv 释放会话租约）；开机 Vulkan 预热重试 2→5 次、失败间隔 2 秒；锁频判据兼容 dmesg 无 maxclk 日志的启动周期；硬件全通检测新增看门狗一项。⑪ 1.1.20 修复重启后应用中心「OES/P 运行状态」打不开（502 Bad Gateway）：面板网关 unix socket 路径 /var/apps/<app>/target 是指向 /vol1 的符号链接，开机时面板服务可能比 /vol1 挂载早几秒（实测早 4 秒），符号链接悬空使 socket 创建抛 EEXIST 并永久跳过，整轮开机周期网关内嵌页 502；现服务端等目录就绪后再 bind、失败每 2 秒重试，运行期 socket 文件被删自动重建；网关 socket 健康判据改为实际可连接（状态体检与硬件全通检测同步）。⑫ 1.1.21 修复安装期前端圈圈备料被 300 秒超时杀掉：/vol1 写入限速下 oes-www-patch apply --defer 实测约 5~6 分钟，旧 timeout 300 会把进程杀在写待办标记之前，导致装完重启后状态栏 GPU/VPU 双环不铺；超时放宽到 900 秒。⑬ 1.1.22 修复相册/影视播放视频画面绿屏、卡顿、播放出错（MEDIA_ERR_DECODE）：oes_hwenc_redirect.so 不再把 libamvenc265 / libx265 重定向到 hevc_v4l2m2m（Wave420L HEVC 硬编），HEVC 硬编输出码流损坏（ffmpeg 解析报 PPS id out of range，播放器解码失败绿屏/卡顿）；回落 HCODEC H.264 硬编（libamvenc264 -> h264_v4l2m2m），即 1.1.15 稳定路线⑭ 1.1.23 HEVC 硬编改为可选开关并修复码流参数集缺失：oes_hwenc_redirect.so 在设置 OES_G12B_ENC265=hevc 时启用 hevc_v4l2m2m（Wave420L），并自动为缺 VPS/SPS/PPS 的 CRA 关键帧补插参数集；默认仍回落 HCODEC H.264（Windows 系统 HEVC 解码器拒绝 Wave420L 码流）。oes_clkfix.ko 升级 v1.0.5：时钟纠正改为 workqueue 异步执行，消除 clk_core_disable/unprepare 重入 WARNING。GPU 锁频写入顺序改为 min→max。⑮ 1.1.24 oes_clkfix.ko 升级 v1.0.6：对 clk_hevc_mux/clk_hevcb_mux 做 max_rate 钳位（<=666666656，fclk_div3），驱动请求 800MHz 被钳到固定分频源、不再切 hifi_pll，根治 clk_core_disable/unprepare 引用计数下溢 WARNING（hifi_pll already disabled/unprepared），并消除冷启动首次播放整段绿屏（解码器按 PLL 时钟初始化导致输出全零帧）。⑯ 1.1.25 注入层 v28 修复 4K HEVC 媒体探测致 mediasrv 崩溃（只对代理视频解码 ctx 做 NAL 解析、B 帧剥离仅 H.264 槽、无符号边界检查）；4K HEVC 8bit/10bit 网页直通播放与 720p 转码实测正常；OES_AVFIX=0 维持不变；状态面板与全通检测新增 CMA 余量只读展示（不做 drop_caches/compact_memory）；补上游全格式硬解 CLI oes-vdec.py/oes-vdec-all（含 --dovi-bl）与 oes-hdr-meta.py；修正 drop-in/README 旧口径并清理 oes-hwcheck-keep.service。⑰ 1.1.26 注入层 v29 修复 HEVC 含 B 帧 720p 转码仅 ~9fps（代理 ctx 释放后地址复用误判 + 缓冲池空转 100ms/帧），实测 60fps 全速、其余素材回归一致。⑱ 1.1.27 合入 c1151（fnOS 1.2.0701）适配：包内新增 codec/c1151 载荷（软解回退版 oes_avfix / oes_hdr_fix / oes_swdec_fallback、3.5 面板服务与 0701 前端工具、oes_clkfix 1.0.7 c1151、meson-vdec 社区解码驱动、Wave420L vpu、amlogic_cpuinfo、panfrost ICD 与 3.5 drop-in），oesp-apply.sh 按内核 c1151-trim 自动走 c1151 分支；3.5 上 H.264 解码改软解回退（OES_AVFIX_H264_HWDEC=0）根治偶发 40s 无响应、HEVC 解码直通软解（OES_AVFIX_HEVC_HWDEC=0）省 0.8~1.6s、H.264 软编 6 线程 + veryfast、HEVC 硬编 Wave420L、GPU 走 panfrost（OpenCL 缩放 + LUT3D 色调映射）；3.18(c1278) 路径行为不变。⑲ 1.1.28 修复卸载时整文件还原 mediasrv.conf 把 cache 退回 /tmp 的问题（改为只回滚 gpu.enable 相关字段，保留 cache 等其它配置）；安装完成后后台自动铺设前端 GPU/VPU 双环，无需等待重启；未改 DTB 时安装日志不再误报 REBOOT_REQUIRED。⑳ 1.1.29 同步上游 v6.3.8 的 G12B 零拷贝长稳加固：oes_venc_m2m.ko 升级 v5.0.1（DMABUF 平面 mmap 与 dmabuf 引用配对，防二次 vunmap / UAF，修复会话拆建负载下的内核 Oops；c1278 版由设备同内核头重编，vermagic 一致）；编码 OUTPUT 由单平面 NV12 升级两平面 NV12M（Y/UV 双 dma-buf 分别提交）。硬件检测对齐上游 v6.3.8：mediasrv PID 改取 systemd MainPID（回落 pgrep），注入链以 /proc/<pid>/maps 实测为准。上游按 /dev/dri 开关 gpu.enable 的改动不适用本包（本包走 Mali Vulkan ICD，无 /dev/dri 也正常），保留 gpu.enable=true。',
        ),
        "platform": ["arm"],
        "categories": ["硬件驱动", "影音娱乐"],
        "icon_url": "./assets/oesp-hwaccel.png",
        "preview_urls": [
            "./assets/preview/oesp-hwaccel-1.png",
            "./assets/preview/oesp-hwaccel-2.png",
        ],
        "readme_url": f"https://raw.githubusercontent.com/{OWNER}/oes-g12b-hwaccel-oesp/main/README.md",
        "bug_report_url": f"https://github.com/{OWNER}/oes-g12b-hwaccel-oesp/issues",
        "maintainer": "老汪不讲武德",
        "maintainer_url": f"https://github.com/{OWNER}/oes-g12b-hwaccel-oesp",
        "distributor": "老汪不讲武德",
        "distributor_url": "https://space.bilibili.com/493481214",
        "run_as": "package",
        "install_type": "root",
        "is_docker": False,
        "service_port": "",
        # FPK manifest: os_min_version = 1.1.3105 / platform = arm
        "os_min_version": "1.1.3105",
    },
}

FPK_RE = re.compile(r"^.+?_(\d+(?:\.\d+)*)_(all|x86|arm)\.fpk$", re.IGNORECASE)
VALID_ARCH = {"all", "x86", "arm"}


def _api_json(path: str, token: str) -> object:
    url = "https://api.github.com/" + path.lstrip("/")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "fndepot-source-builder/1.0",
            "Accept": "application/vnd.github+json",
        },
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_releases(repo: str, token: str | None = None) -> list[dict]:
    """取仓库全部 Release。

    列表接口偶发返回空（新建 Release 的索引延迟，或 fork 仓库的限制），
    此时回退为「枚举 tags → 按 tag 精确取 Release」，保证版本不丢。
    """
    token = token or os.environ.get("GITHUB_TOKEN") or ""
    data = _api_json(f"repos/{OWNER}/{repo}/releases?per_page=100", token)
    if not isinstance(data, list):
        raise RuntimeError(f"{repo}: GitHub API 未返回列表：{str(data)[:200]}")
    if data:
        return data
    tags = _api_json(f"repos/{OWNER}/{repo}/tags?per_page=100", token)
    out: list[dict] = []
    for tag in tags if isinstance(tags, list) else []:
        name = tag.get("name", "") if isinstance(tag, dict) else ""
        if not name:
            continue
        try:
            rel = _api_json(
                f"repos/{OWNER}/{repo}/releases/tags/{quote(name, safe='')}", token
            )
        except Exception:
            continue  # 普通 tag（没有 Release）跳过
        if isinstance(rel, dict) and rel.get("tag_name"):
            out.append(rel)
    if out:
        print(f"  [{repo}] 列表接口为空，已按 tags 回退取回 {len(out)} 个 Release", file=sys.stderr)
    return out


def to_cst(iso_utc: str) -> str:
    """GitHub 的 UTC 时间转 ISO 8601 +08:00。"""
    if not iso_utc:
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")
    t = dt.datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    return t.astimezone(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")


def clean_changelog(name: str, body: str, version: str) -> str:
    text = (name or "").strip()
    if not text:
        for line in (body or "").splitlines():
            line = line.strip().lstrip("#").strip()
            if line:
                text = line
                break
    # 去掉标题开头重复的版本号，例如 "ipsense 1.1.29 · "
    text = re.sub(r"^[\w\-\s\.]*?" + re.escape(version) + r"\s*[·\-:：]?\s*", "", text).strip()
    text = re.sub(r"^OESP 风扇助手\s*[\d\.]+\s*[·\-:：]?\s*", "", text).strip()
    if len(text) > 160:
        text = text[:157].rstrip() + "…"
    return text or f"版本 {version}"


def version_key(v: str):
    parts = []
    for p in v.split("."):
        parts.append((0, int(p)) if p.isdigit() else (1, p))
    return tuple(parts)


def build_releases(repo: str, latest_only: bool) -> dict:
    releases = fetch_releases(repo)
    out: dict[str, dict] = {}
    skipped = []

    for rel in releases:
        if rel.get("draft"):
            continue
        pkgs: dict[str, dict] = {}
        version = None

        for asset in rel.get("assets", []):
            name = asset.get("name", "")
            m = FPK_RE.match(name)
            if not m:
                continue  # 跳过 ipsense-agent-bridge.zip 等非 FPK 附件
            version, arch = m.group(1), m.group(2).lower()
            if arch not in VALID_ARCH:
                continue
            entry = {
                "download_url": asset["browser_download_url"],
                "size": int(asset["size"]),
            }
            digest = asset.get("digest") or ""
            if digest.startswith("sha256:") and len(digest) == 71:
                entry["sha256"] = digest[7:]
            pkgs[arch] = entry

        if not pkgs or not version:
            skipped.append(rel.get("tag_name", "?") + " (无 FPK 资产)")
            continue

        node = {
            "changelog": clean_changelog(rel.get("name", ""), rel.get("body", ""), version),
            "updated_at": to_cst(rel.get("published_at") or rel.get("created_at")),
            "packages": {k: pkgs[k] for k in ("all", "x86", "arm") if k in pkgs},
        }
        os_min = APPS[_app_key_by_repo(repo)].get("os_min_version")
        if os_min:
            node["os_min_version"] = os_min
        # 版本号 + 架构文件视为不可变；同一版本被重复发布时保留信息更全的一条
        if version not in out or len(pkgs) > len(out[version]["packages"]):
            out[version] = node

    if skipped:
        print(f"  [{repo}] 跳过的 release: {', '.join(skipped)}", file=sys.stderr)

    if latest_only and out:
        newest = sorted(out, key=version_key)[-1]
        out = {newest: out[newest]}

    return {v: out[v] for v in sorted(out, key=version_key)}


def _app_key_by_repo(repo: str) -> str:
    for k, v in APPS.items():
        if v["repo"] == repo:
            return k
    raise KeyError(repo)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--latest-only", action="store_true", help="每个应用只保留最新版本（默认保留全部历史版本）")
    ap.add_argument("--dry-run", action="store_true", help="只打印统计，不写 fnpack.json")
    args = ap.parse_args()

    apps_out = {}
    for key, meta in APPS.items():
        print(f"拉取 {OWNER}/{meta['repo']} 的 Releases …")
        rels = build_releases(meta["repo"], args.latest_only)
        if not rels:
            print(f"  ✗ {key}: 没有可用版本，终止", file=sys.stderr)
            return 1
        app = {k: v for k, v in meta.items() if k != "repo"}
        app["releases"] = rels
        apps_out[key] = app
        pkg_count = sum(len(r["packages"]) for r in rels.values())
        print(f"  ✓ {key}: {len(rels)} 个版本 / {pkg_count} 个安装包，最新 {sorted(rels, key=version_key)[-1]}")

    doc = {"schema_version": "2", "source_info": SOURCE_INFO, "apps": apps_out}

    if args.dry_run:
        print("\n--dry-run，未写文件。")
        return 0

    # 用 write_bytes 固定 UTF-8 + LF，避免 Windows 上被转成 CRLF，
    # 保证 GitHub 与本地的字节数、以及 sha256/size 口径一致。
    OUT.write_bytes((json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"\n已生成 {OUT} ({OUT.stat().st_size} 字节)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
