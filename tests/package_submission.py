# -*- coding: utf-8 -*-
"""按比赛命名规范整理提交包：AI原生代码创意编程—校园服务与管理—{团队}—{材料名}"""
import argparse
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(ROOT, "参赛材料")
PREFIX = "AI原生代码创意编程—校园服务与管理"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", default="团队名称", help="团队名称（缺省用占位符）")
    ap.add_argument("--out", default=None, help="输出目录（默认 提交包/）")
    args = ap.parse_args()
    team = args.team.strip() or "团队名称"
    out = args.out or os.path.join(ROOT, "提交包")
    os.makedirs(out, exist_ok=True)

    def name(material):
        return f"{PREFIX}—{team}—{material}"

    copies = [
        (os.path.join(MAT, "01_软件设计与开发文档.docx"), name("软件设计与开发文档.docx")),
        (os.path.join(MAT, "02_AI编程互动截图清单.docx"), name("AI编程互动截图清单.docx")),
        (os.path.join(MAT, "03_测试与验证报告.docx"), name("测试与验证报告.docx")),
        (os.path.join(MAT, "04_演示视频脚本.docx"), name("演示视频脚本.docx")),
        (os.path.join(ROOT, "deploy", "部署说明.md"), name("部署与访问说明.md")),
        (os.path.join(MAT, "演示二维码.png"), name("演示二维码.png")),
    ]
    # 源码包：优先根目录的“比赛版”源码 zip
    for cand in [os.path.join(os.path.dirname(ROOT), "校园场地预约系统-比赛版-AI原生代码创意编程.zip"),
                 os.path.join(ROOT, "校园场地预约系统-比赛版-AI原生代码创意编程.zip")]:
        if os.path.exists(cand):
            copies.append((cand, name("作品源码.zip")))
            break

    done, missing = [], []
    for src, dstname in copies:
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out, dstname))
            done.append(dstname)
        else:
            missing.append(os.path.basename(src))

    # 截图目录与占位说明
    shot_dir = os.path.join(out, "AI互动截图")
    os.makedirs(shot_dir, exist_ok=True)
    with open(os.path.join(shot_dir, "README-截图命名与清单.txt"), "w", encoding="utf-8") as f:
        f.write("把拍好的截图放到本目录，命名：\n")
        f.write(f"{PREFIX}—{team}—AI互动截图-01-首轮对话.png\n")
        f.write("…（02~16 对应 02_AI编程互动截图清单）\n\n")
        f.write("必拍：01 首轮 AI 对话（真实历史，不可重建）、13 公网部署、14 二维码/手机访问、15 环境变量与数据库开关。\n")
        f.write("脱敏：不得出现 API Key、密码、token、真实姓名/学号/手机号。\n")

    with open(os.path.join(out, "README-提交前必做.txt"), "w", encoding="utf-8") as f:
        f.write(f"提交包（团队：{team}）\n")
        f.write("==========================================\n")
        f.write("已自动放入：设计文档、截图清单、测试与验证报告、视频脚本、部署说明、源码包（如已打包）、二维码（如已生成）。\n\n")
        f.write("还需你手工补：\n")
        f.write("1) AI互动截图/ 目录：放 01~16 张截图，首轮 AI 对话截图必须真实（WorkBuddy 历史或本会话最早消息）。\n")
        f.write("2) 演示视频.mp4：按 04_演示视频脚本 录制，MP4 ≤50MB，总时长≤10分钟；导出后改名：\n")
        f.write(f"   {PREFIX}—{team}—项目演示视频.mp4\n")
        f.write("3) 团队信息：文档封面的“团队名称/成员”占位符需替换（可用 Word 编辑后重新另存）。\n")
        f.write("4) 公网链接/二维码：部署后运行 deploy/make_qr.py 生成 演示二维码.png，再重跑本脚本。\n")
        f.write("5) 视频/截图中的公网链接、团队名与文档保持一致。\n")
        if missing:
            f.write("\n本次未找到（部署后再补）：" + "、".join(missing) + "\n")

    print(f"提交包已生成：{out}")
    for n in done:
        print("  +", n)
    if missing:
        print("  未找到（可后补）:", "、".join(missing))


if __name__ == "__main__":
    main()
