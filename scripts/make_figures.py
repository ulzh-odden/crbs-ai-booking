# -*- coding: utf-8 -*-
"""生成实验报告插图（matplotlib）：架构数据流图 / 预约状态机 / 联调时序图

说明：图中不写"图 N"编号，编号与图题在 docx 里由题注段落给出。
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "figures")
os.makedirs(OUT, exist_ok=True)

for f in [r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simsun.ttc"]:
    if os.path.exists(f):
        from matplotlib import font_manager
        font_manager.fontManager.addfont(f)
        name = font_manager.FontProperties(fname=f).get_name()
        plt.rcParams["font.sans-serif"] = [name]
        break
plt.rcParams["axes.unicode_minus"] = False

BLUE, LIGHT = "#2f6fb3", "#eaf2fb"
GREEN, LIGHT_G = "#3a9d5d", "#eaf7ee"
ORANGE, LIGHT_O = "#d9822b", "#fdf1e3"
RED, LIGHT_R = "#c0392b", "#fdecea"
GRAY = "#5b6470"


def box(ax, x, y, w, h, text, face=LIGHT, edge=BLUE, fs=10, tc="#1f2d3d", bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.4, edgecolor=edge, facecolor=face, zorder=2))
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                color=tc, fontweight="bold" if bold else "normal", zorder=3, linespacing=1.45)


def arrow(ax, p1, p2, text="", color=BLUE, fs=8.6, toff=(0, 0.24), tcolor=None, ha="center"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=13, linewidth=1.5,
                                 color=color, zorder=1, shrinkA=0, shrinkB=0))
    if text:
        mx, my = (p1[0] + p2[0]) / 2 + toff[0], (p1[1] + p2[1]) / 2 + toff[1]
        ax.text(mx, my, text, ha=ha, va="center", fontsize=fs, color=tcolor or color, zorder=4,
                bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none"))


# ---------------------------------------------------------------- 图1 架构
def fig_arch():
    fig, ax = plt.subplots(figsize=(10.2, 6.0), dpi=200)
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 6.0)
    ax.axis("off")

    # 前端
    box(ax, 0.15, 2.25, 2.95, 3.15, "", face="#f7faff", edge=BLUE)
    ax.text(1.625, 5.12, "浏览器 · 静态前端（8081）", ha="center", fontsize=9.6, fontweight="bold", color=BLUE)
    for i, t in enumerate(["8 个 HTML 页面（实验四原型）", "store.js：Promise 数据层", "api.js：统一请求 / 令牌 / 错误码", "ui.js：渲染与交互（未改动代码）"]):
        ax.text(0.32, 4.62 - i * 0.52, "· " + t, fontsize=8.4, color="#333333")

    # 后端
    box(ax, 4.05, 1.15, 3.0, 4.25, "", face="#fbfcfd", edge=GREEN)
    ax.text(5.55, 5.12, "SpringBoot 后端（8080）", ha="center", fontsize=9.6, fontweight="bold", color=GREEN)
    layers = [("Controller 层", "参数校验 / 权限 / 统一响应"),
              ("Service 层", "业务规则 / 事务 / 唯一索引兜底"),
              ("Mapper 层", "MyBatis-Plus / 逻辑删除")]
    for i, (a, b) in enumerate(layers):
        y = 4.32 - i * 0.86
        box(ax, 4.22, y, 2.66, 0.62, f"{a}\n{b}", face=LIGHT_G, edge=GREEN, fs=8.3)
    ax.text(5.55, 1.55, "JwtUtil（HMAC-SHA256）\nLoginInterceptor · CORS\nGlobalExceptionHandler · 统一响应",
            ha="center", va="center", fontsize=7.2, color=GREEN, linespacing=1.5)

    # 数据库
    box(ax, 7.55, 1.85, 2.4, 3.35, "", face="#fdf6ec", edge=ORANGE)
    ax.text(8.75, 4.92, "MySQL 8.0（3306）", ha="center", fontsize=9.6, fontweight="bold", color=ORANGE)
    for i, t in enumerate(["campus_booking", "t_user / t_room", "t_slot / t_reservation",
                           "唯一索引 uk_reservation_active_slot"]):
        ax.text(7.68, 4.42 - i * 0.46, "· " + t, fontsize=7.9, color="#333333")

    # 箭头：前端 → 后端（请求） / 后端 → 前端（响应）
    arrow(ax, (3.12, 4.55), (4.02, 4.55), "① HTTP 请求\nJSON + Bearer Token", BLUE, toff=(0, 0.34))
    arrow(ax, (4.02, 3.35), (3.12, 3.35), "② 统一响应\n{code, msg, data}", GREEN, toff=(0, -0.36))
    # 后端 ↔ 数据库
    arrow(ax, (7.07, 4.55), (7.52, 4.55), "③ JDBC", ORANGE, toff=(0, 0.22))
    arrow(ax, (7.52, 3.55), (7.07, 3.55), "④ 结果集", ORANGE, toff=(0, -0.24))

    ax.text(0.15, 0.55, "跨域说明：前端 8081 与后端 8080 分离部署，后端 CORS 放行 8081/5500 并允许 Authorization 请求头；前端只判断响应体 code，不看 HTTP 状态码。\n"
                        "并发兜底：预约冲突不依赖前端\"先查再写\"，由数据库四列唯一索引（room_id, slot_date, slot_id, occupancy_marker）保证同一时段只有一条有效占用。",
            fontsize=8.0, color=GRAY, linespacing=1.6)
    fig.savefig(os.path.join(OUT, "fig1_architecture.png"), bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("fig1 ok")


# ---------------------------------------------------------------- 图2 状态机
def fig_state():
    fig, ax = plt.subplots(figsize=(10.0, 4.9), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.6)
    ax.axis("off")

    box(ax, 0.25, 2.50, 1.95, 0.95, "提交预约 · PENDING\noccupancy_marker = 1", face=LIGHT, edge=BLUE, fs=8.6, bold=True)
    box(ax, 3.55, 3.55, 2.05, 0.95, "管理员通过 · APPROVED\noccupancy_marker = 1", face=LIGHT_G, edge=GREEN, fs=8.6, bold=True)
    box(ax, 3.55, 1.45, 2.05, 0.95, "管理员拒绝 · REJECTED\noccupancy_marker = NULL", face=LIGHT_R, edge=RED, fs=8.6, bold=True)
    box(ax, 7.15, 2.50, 2.10, 0.95, "取消预约 · CANCELLED\noccupancy_marker = NULL", face=LIGHT_O, edge=ORANGE, fs=8.6, bold=True)

    arrow(ax, (2.22, 3.15), (3.51, 3.85), "① 审批通过", GREEN, toff=(0, 0.24))
    arrow(ax, (2.22, 2.82), (3.51, 2.10), "② 审批拒绝", RED, toff=(0, -0.24))
    arrow(ax, (2.22, 2.97), (7.11, 2.97), "③ 学生本人取消 / 管理员强制取消", ORANGE, toff=(0, 0.30))
    arrow(ax, (5.64, 3.75), (7.11, 3.10), "④ 管理员强制取消", ORANGE, toff=(0.30, 0.26))

    ax.text(0.25, 0.55, "规则：① PENDING / APPROVED 视为占用；REJECTED / CANCELLED / 逻辑删除时 occupancy_marker 置 NULL，时段立即释放。\n"
                        "      ② 同一 (room_id, slot_date, slot_id) 只允许一条 occupancy_marker = 1 的记录，重复提交由唯一索引兜底返回 1004。\n"
                        "      ③ 逻辑删除预约时必须同步把 occupancy_marker 置 NULL，避免\"已删除仍占位\"。",
            fontsize=8.2, color=GRAY, linespacing=1.6)
    fig.savefig(os.path.join(OUT, "fig2_state_machine.png"), bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("fig2 ok")


# ---------------------------------------------------------------- 图3 时序
def fig_seq():
    fig, ax = plt.subplots(figsize=(10.2, 6.0), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    parts = [("浏览器\n(detail.html)", 1.0), ("api.js / store.js", 2.75), ("Controller", 4.6), ("Service", 6.25), ("Mapper / MySQL", 8.7)]
    for name, x in parts:
        ax.text(x, 5.62, name, ha="center", va="center", fontsize=8.8, fontweight="bold", color=BLUE)
        ax.plot([x, x], [0.55, 5.18], color="#b9c8db", linewidth=1, linestyle=(0, (4, 4)), zorder=0)

    steps = [
        (1.0, 2.75, "① 点击空闲时段 → 确认预约", BLUE),
        (2.75, 4.6, "② POST /api/reservations（Bearer Token）", BLUE),
        (4.6, 6.25, "③ 校验角色 / 场地 / 日期 / 时段 / 过期", GREEN),
        (6.25, 8.7, "④ 查询有效占用 + 唯一索引约束", ORANGE),
        (8.7, 6.25, "⑤ 插入成功 / DuplicateKeyException", ORANGE),
        (6.25, 4.6, "⑥ 返回 Reservation（PENDING）", GREEN),
        (4.6, 2.75, "⑦ {code:0, msg, data}", GREEN),
        (2.75, 1.0, "⑧ 重新拉取矩阵 → 该格变 mine", BLUE),
    ]
    y = 4.75
    for x1, x2, text, color in steps:
        arrow(ax, (x1, y), (x2, y), "", color)
        ax.text((x1 + x2) / 2, y + 0.30, text, ha="center", va="center", fontsize=8.2, color=color,
                bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none"), zorder=4)
        y -= 0.54

    ax.text(0.35, 0.18, "异常分支：任一业务校验不通过 → BizException → GlobalExceptionHandler → {code:1001/1002/1003/1004, msg}；"
                        "前端 api.js 统一判 code，1004 直接 toast msg，1002 清登录态并跳 login.html?redirect=。",
            fontsize=7.9, color=GRAY)
    fig.savefig(os.path.join(OUT, "fig3_sequence.png"), bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("fig3 ok")


fig_arch()
fig_state()
fig_seq()
print("figures saved to", OUT)
