#!/usr/bin/env python3
"""
CET-6 WritingLab Masterclass Validator & Compiler.

Validates structured teaching modules under data/src/ and generates:
  - docs/                         : 12 publication-grade Markdown teaching chapters
  - data/masterclass_data.json    : Compiled structured JSON dataset (with live word counts)
  - data/masterclass_bundle.js    : Zero-CORS offline/web JS bundle powering index.html

Usage:
  python scripts/build_masterclass.py          # validate & rebuild all artifacts
  python scripts/build_masterclass.py --check  # validate only (for CI)
"""

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "data" / "src"
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
CASES_DIR = DOCS_DIR / "04_八大高频真题全流程手术台"


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text))


def load_and_validate():
    errors = []
    req_files = [
        "01_grading_and_bands.json",
        "02_four_cuts_and_traps.json",
        "03_structure_and_cohesion.json",
        "04_cases_1_to_4.json",
        "05_cases_5_to_8.json",
        "06_sentence_blueprint.json",
        "07_cases_9_to_11.json",
    ]
    loaded = {}
    for fn in req_files:
        p = SRC_DIR / fn
        if not p.exists():
            errors.append(f"MISSING source file: {fn}")
            continue
        try:
            loaded[fn] = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            errors.append(f"JSON PARSE ERROR in {fn}: {e}")

    if errors:
        return None, errors

    grading = loaded["01_grading_and_bands.json"]
    four_cuts = loaded["02_four_cuts_and_traps.json"]
    structure = loaded["03_structure_and_cohesion.json"]
    cases = (
        loaded["04_cases_1_to_4.json"]
        + loaded["05_cases_5_to_8.json"]
        + loaded["07_cases_9_to_11.json"]
    )
    blueprint = loaded["06_sentence_blueprint.json"]

    # Validate grading & 3-band cases
    if len(grading.get("fScanSteps", [])) < 3:
        errors.append("grading.fScanSteps must have >= 3 steps")
    if len(grading.get("sixKillers", [])) < 6:
        errors.append("grading.sixKillers must have >= 6 items")
    if len(grading.get("threeBandCases", [])) < 2:
        errors.append("grading.threeBandCases must have >= 2 cases")
    for bc in grading.get("threeBandCases", []):
        if len(bc.get("bands", [])) != 3:
            errors.append(f"3-band case {bc.get('id')} must have 3 bands")
        for b in bc.get("bands", []):
            full_text = " ".join(p["text"] for p in b.get("paragraphs", []))
            b["wordCount"] = count_words(full_text)
            if b["wordCount"] < 140:
                errors.append(f"3-band case {bc['id']} {b['shortScore']}: wordCount={b['wordCount']} (<140)")

    # Validate four cuts & traps & diagnostic quizzes
    if len(four_cuts.get("fourCuts", [])) != 4:
        errors.append("fourCuts must have exactly 4 cuts")
    if len(four_cuts.get("trapAtlas", [])) < 10:
        errors.append("trapAtlas must have >= 10 real exam traps")
    if len(four_cuts.get("diagnosticQuizzes", [])) < 8:
        errors.append("diagnosticQuizzes must have >= 8 items")
    for q in four_cuts.get("diagnosticQuizzes", []):
        correct_cnt = sum(1 for o in q.get("options", []) if o.get("correct"))
        if correct_cnt != 1:
            errors.append(f"quiz {q.get('id')}: expected exactly 1 correct option, got {correct_cnt}")

    # Validate structure & cohesion
    if len(structure.get("skeletons", [])) != 3:
        errors.append("structure.skeletons must have 3 skeletons")
    if len(structure.get("peelEngine", {}).get("makeovers", [])) < 2:
        errors.append("structure.peelEngine.makeovers must have >= 2 examples")
    if len(structure.get("cohesionMastery", [])) < 4:
        errors.append("structure.cohesionMastery must have >= 4 techniques")

    # Validate zero-semicolon 10-sentence blueprint
    bp_slots = blueprint.get("slots", [])
    bp_matrix = blueprint.get("patternMatrix", [])
    bp_samples = blueprint.get("liveSamples", [])
    if len(bp_slots) != 10:
        errors.append(f"blueprint.slots must have exactly 10 slots (S1-S10), got {len(bp_slots)}")
    if len(bp_matrix) < 12:
        errors.append(f"blueprint.patternMatrix must have >= 12 patterns, got {len(bp_matrix)}")
    if len(bp_samples) < 3:
        errors.append(f"blueprint.liveSamples must have >= 3 samples, got {len(bp_samples)}")

    def check_no_semicolon(label: str, text: str):
        if ";" in (text or ""):
            errors.append(f"SEMICOLON FORBIDDEN in blueprint {label}: {text}")

    for r in blueprint.get("zeroSemicolonRules", []):
        check_no_semicolon(f"rule({r.get('name')}).exampleEn", r.get("exampleEn", ""))
    for sl in bp_slots:
        if len(sl.get("patterns", [])) < 3:
            errors.append(f"blueprint slot {sl.get('slot')} must have >= 3 patterns")
        for c_txt in sl.get("connectors", []):
            check_no_semicolon(f"{sl.get('slot')}.connector", c_txt)
        for pt in sl.get("patterns", []):
            check_no_semicolon(f"{sl.get('slot')}.{pt.get('name')}.formula", pt.get("formula", ""))
            check_no_semicolon(f"{sl.get('slot')}.{pt.get('name')}.exampleEn", pt.get("exampleEn", ""))
    for pm in bp_matrix:
        check_no_semicolon(f"matrix.{pm.get('id')}.formula", pm.get("formula", ""))
        check_no_semicolon(f"matrix.{pm.get('id')}.exampleEn", pm.get("exampleEn", ""))
    for sm in bp_samples:
        all_en = []
        for p in sm.get("paragraphs", []):
            for s in p.get("sentences", []):
                check_no_semicolon(f"sample.{sm.get('id')}.{s.get('slot')}", s.get("en", ""))
                all_en.append(s.get("en", ""))
        sm["wordCount"] = count_words(" ".join(all_en))
        if sm["wordCount"] < 160 or sm["wordCount"] > 220:
            errors.append(f"blueprint sample {sm.get('id')}: wordCount={sm['wordCount']} out of range (160-220)")

    # Validate 11 real exam surgical cases
    if len(cases) != 11:
        errors.append(f"Expected 11 surgical cases, got {len(cases)}")
    ranks = [c.get("rank") for c in cases]
    if ranks != list(range(1, 12)):
        errors.append(f"Cases ranks must be 1..11 in order, got {ranks}")

    for c in cases:
        paras = c.get("paragraphs", [])
        if len(paras) < 3:
            errors.append(f"{c['id']}: expected 3 paragraphs, got {len(paras)}")
        all_en = []
        sent_count = 0
        for pi, p in enumerate(paras):
            sents = p.get("sentences", [])
            if not sents:
                errors.append(f"{c['id']} para {pi+1}: empty sentences")
            for s in sents:
                sent_count += 1
                if not s.get("en") or not s.get("zh") or not s.get("mentorNote") or not s.get("role"):
                    errors.append(f"{c['id']} para {pi+1}: incomplete sentence fields")
                if c.get("rank", 0) >= 9 and ";" in s.get("en", ""):
                    errors.append(f"{c['id']} para {pi+1}: SEMICOLON FORBIDDEN in 2026.6 zero-semicolon case")
                all_en.append(s["en"])
        wc = count_words(" ".join(all_en))
        c["wordCount"] = wc
        c["sentenceCount"] = sent_count
        if wc < 165 or wc > 245:
            errors.append(f"{c['id']}: essay wordCount={wc} out of CET-6 sweet-spot range (165-245)")

    payload = {
        "generatedAt": "2026-12-11",
        "stats": {
            "cases": len(cases),
            "threeBandEssays": sum(len(x["bands"]) for x in grading["threeBandCases"]),
            "trapAtlas": len(four_cuts["trapAtlas"]),
            "quizzes": len(four_cuts["diagnosticQuizzes"]),
            "skeletons": len(structure["skeletons"]),
            "annotatedSentences": sum(c["sentenceCount"] for c in cases),
            "blueprintSlots": len(bp_slots),
            "blueprintPatterns": sum(len(sl["patterns"]) for sl in bp_slots),
            "patternMatrix": len(bp_matrix),
            "liveSamples": len(bp_samples),
        },
        "grading": grading,
        "fourCuts": four_cuts,
        "structure": structure,
        "blueprint": blueprint,
        "cases": cases,
    }
    return payload, errors


def render_overview_md(payload: dict) -> str:
    lines = [
        "# CET-6 WritingLab · 真题审题、谋篇与高分逻辑精讲总览",
        "",
        "> **核心理念**：以**完整高质量教学为主、测试仅为辅助**。解决“手里有语料，但上考场不会审题、不会搭架、句间不连贯、不懂阅卷官偏好”的最后一公里痛点。",
        "> **在线交互精讲馆**：<https://tommy-hang.github.io/cet6-writing2/>  ",
        "> **配套语料库（写作+翻译）**：<https://tommy-hang.github.io/cet6-writing/> ｜ **配套 1600 核心词库**：<https://tommy-hang.github.io/cet6-vocabulary/>",
        "",
        "---",
        "",
        "## 一、 推荐精读顺序（3 天打通写作大脑中枢）",
        "",
        "1. **[01_阅卷老师30秒心理与同题三档解剖.md](01_阅卷老师30秒心理与同题三档解剖.md)** — 看透阅卷人 30 秒 F 型眼动路线与 6 大降档雷区，对比同一道真题的 **8 分 vs 11 分 vs 14 分** 逐句差距。",
        "2. **[02_四刀审题法与10大跑题雷区排雷.md](02_四刀审题法与10大跑题雷区排雷.md)** — 掌握 2 分钟机械可执行的「四刀审题法」，扫清近 6 年 10 大真题高频偏题陷阱。",
        "3. **[03_谋篇布局与流水级逻辑连贯心法.md](03_谋篇布局与流水级逻辑连贯心法.md)** — 吃透 3 套反模板逻辑骨架、主体段 PEEL 四步多米诺引擎、4 招隐性连贯术（摘要名词回指 + 三处精准放亮点法则）。",
        f"4. **[03b_黄金10句逐句施工图与零分号句型大全.md](03b_黄金10句逐句施工图与零分号句型大全.md)** — 全程零分号！将 180–200 词精准拆解为 S1–S10 十个槽位，涵盖 {payload['stats']['blueprintPatterns']} 套零分号常用句型例句、{payload['stats']['patternMatrix']} 大句式位置速查矩阵及 {payload['stats']['liveSamples']} 篇 2026.6 完整样板组装示范。",
        "5. **十一大高频真题全流程手术台（涵盖近 6 年核心高频题型 + 2026.6 最新三套零分号 10 句全流程示范）**：",
        "",
        "| 考频顺位 | 真题场次 | 手术台篇章 | 题型与逻辑骨架 | 14 分范文字数 |",
        "| :---: | :---: | :--- | :--- | :---: |",
    ]
    for c in payload["cases"]:
        rel = f"04_八大高频真题全流程手术台/{c['fileSlug']}.md"
        lines.append(
            f"| **TOP {c['rank']:02d}** | {c['exam']} | [{c['title']}]({rel}) | {c['typeTag']}（{c['skeleton'].split('·')[0].strip()}） | {c['wordCount']} 词 |"
        )
    lines.append("")
    return "\n".join(lines)


def render_grading_md(g: dict) -> str:
    lines = [
        f"# 01 · {g['title']}",
        "",
        f"> {g['subtitle']}",
        "",
        "---",
        "",
        "## 一、 阅卷老师 30 秒 F 型扫卷眼动路线",
        "",
        "| 时间窗口 | 扫描区域 | 阅卷人真正在看什么 | 定档后果 |",
        "| :---: | :--- | :--- | :--- |",
    ]
    for s in g["fScanSteps"]:
        lines.append(f"| **{s['window']}** | **{s['zone']}** | {s['whatExaminerSees']} | {s['verdict']} |")
    lines += ["", "## 二、 阅卷官最反感的 6 大“秒杀降档雷区”", ""]
    for i, k in enumerate(g["sixKillers"], 1):
        lines.append(f"{i}. **{k['name']}**")
        lines.append(f"   - **典型症状**：{k['symptom']}")
        lines.append(f"   - **扣分代价**：{k['cost']}")
    lines += ["", "## 三、 阅卷官真正喜爱的 4 大 14 分特质", ""]
    for i, lv in enumerate(g["examinerLoves"], 1):
        lines.append(f"{i}. **{lv['trait']}**：{lv['why']}")
    lines += ["", "---", "", "## 四、 同题三档实景解剖（8 分 vs 11 分 vs 14 分）", ""]
    for bc in g["threeBandCases"]:
        lines += [
            f"### 标本：{bc['exam']} · {bc['topic']}",
            "",
            f"> **原题**：*{bc['prompt']}*",
            "",
            f"**核心提分洞察**：{bc['takeaway']}",
            "",
        ]
        for b in bc["bands"]:
            lines += [
                f"#### {b['score']}（{b['wordCount']} 词）",
                "",
                f"> {b['verdict']}",
                "",
            ]
            for pi, p in enumerate(b["paragraphs"], 1):
                lines.append(f"**第 {pi} 段**：")
                lines.append(f"> {p['text']}")
                lines.append(f"- {p['diagnosis']}")
                lines.append("")
    return "\n".join(lines)


def render_four_cuts_md(fc: dict) -> str:
    lines = [
        f"# 02 · {fc['title']}",
        "",
        f"> {fc['subtitle']}",
        "",
        "---",
        "",
        "## 一、 考场 2 分钟「四刀审题法」",
        "",
    ]
    for c in fc["fourCuts"]:
        lines += [
            f"### {c['cut']} —— {c['goal']}",
            "",
            f"- **执行动作**：{c['how']}",
            f"- **真题示例**：`{c['examplePrompt']}`",
            f"- **❌ 常见踩坑**：{c['badMove']}",
            f"- **✅ 14 分切法**：{c['goodMove']}",
            "",
        ]
    lines += [
        "---",
        "",
        "## 二、 近 6 年 10 大真题审题排雷图谱",
        "",
        "| 场次 | 核心题干 | 精准限定交集 | ❌ 典型偏题雷区 | ✅ 14 分核心立意 |",
        "| :---: | :--- | :--- | :--- | :--- |",
    ]
    for t in fc["trapAtlas"]:
        lines.append(f"| **{t['exam']}** | *{t['prompt']}* | {t['scope']} | {t['fatalTrap']} | {t['goldenThesis']} |")
    lines += ["", "---", "", "## 三、 辅助自测：8 道 60 秒审题准度诊断", ""]
    for i, q in enumerate(fc["diagnosticQuizzes"], 1):
        lines += [
            f"### 题 {i}（{q['exam']}）",
            f"> *{q['prompt']}*",
            f"**思考**：{q['question']}",
            "",
        ]
        for o in q["options"]:
            mark = "✅" if o["correct"] else "❌"
            lines.append(f"- **{o['label']}.** {o['text']}")
            lines.append(f"  - {mark} **解析**：{o['explain']}")
        lines.append("")
    return "\n".join(lines)


def render_structure_md(st: dict) -> str:
    lines = [
        f"# 03 · {st['title']}",
        "",
        f"> {st['subtitle']}",
        "",
        "---",
        "",
        "## 一、 三套高弹性“反模板”逻辑骨架",
        "",
    ]
    for sk in st["skeletons"]:
        lines += [
            f"### {sk['code']}：{sk['name']}（{sk['share']}）",
            f"- **适用题型**：{sk['fitFor']}",
            f"- **黄金配比**：`{sk['formula']}`",
            f"- **对应真题手术台**：{sk['realCases']}",
            "",
        ]
        for p in sk["paragraphs"]:
            lines.append(f"**{p['part']}**")
            for step in p["steps"]:
                lines.append(f"- {step}")
            lines.append("")

    pe = st["peelEngine"]
    lines += [
        "---",
        "",
        "## 二、 主体段「PEEL 四步多米诺推进引擎」",
        "",
        f"> {pe['intro']}",
        "",
    ]
    for s in pe["steps"]:
        lines.append(f"- **{s['letter']} · {s['name']}**：{s['desc']}")
    lines.append("")
    for mk in pe["makeovers"]:
        lines += [
            f"### {mk['topic']}",
            f"**{mk['beforeLabel']}**",
            f"> {mk['beforeText']}",
            f"- **病灶诊断**：{mk['beforeProblem']}",
            "",
            f"**{mk['afterLabel']}**",
        ]
        for pt in mk["afterParts"]:
            lines.append(f"- **[{pt['tag']}]** *{pt['text']}*")
        lines.append("")

    lines += ["---", "", "## 三、 4 招阅卷官最爱的“隐性连贯术”", ""]
    for cm in st["cohesionMastery"]:
        lines += [f"### {cm['num']}：{cm['title']}", "", f"{cm['principle']}", ""]
        if "badExample" in cm:
            lines += [
                f"- ❌ **断裂句群**：*{cm['badExample']}*",
                f"- ✅ **接力连贯**：*{cm['goodExample']}*",
                f"- 💡 **拆解**：{cm['note']}",
                "",
            ]
        if "shellNouns" in cm:
            lines += ["| 学术摘要名词回指 | 中文含义 | 高频适用语境 |", "| :--- | :--- | :--- |"]
            for sn in cm["shellNouns"]:
                lines.append(f"| `{sn['phrase']}` | {sn['zh']} | {sn['use']} |")
            lines.append("")
        if "matrix" in cm:
            lines += ["| 逻辑功能 | ❌ 告别机械套词 | ✅ 14 分语义级过渡 |", "| :--- | :--- | :--- |"]
            for m in cm["matrix"]:
                lines.append(f"| **{m['fn']}** | ~~{m['avoid']}~~ | `{m['use']}` |")
            lines.append("")
        if "hooks" in cm:
            for hk in cm["hooks"]:
                lines.append(f"- **{hk['spot']}**：{hk['move']}")
            lines.append("")
    return "\n".join(lines)


def render_blueprint_md(bp: dict) -> str:
    wm = bp["wordMath"]
    lines = [
        f"# 03b · {bp['title']}",
        "",
        f"> {bp['subtitle']}",
        "",
        "---",
        "",
        "## 一、 为什么是 10 句话？字数与句数黄金配比",
        "",
        f"- **总字数目标**：{wm['targetWords']}",
        f"- **单句均长**：{wm['avgPerSent']}",
        f"- **段落句数配比**：{wm['allocation']}",
        f"- **高光节奏原则**：{wm['coreRule']}",
        "",
        "### 零分号三大黄金替代法（彻底告别分号，零语法失误）",
        "",
    ]
    for r in bp["zeroSemicolonRules"]:
        lines += [
            f"- **{r['name']}**：{r['desc']}",
            f"  - 例句：*{r['exampleEn']}*",
            f"  - 译文：{r['exampleZh']}",
        ]
    lines += ["", "---", "", "## 二、 S1–S10 逐句全息排兵布阵图（含 37 套零分号常用句型与例句）", ""]
    for sl in bp["slots"]:
        lines += [
            f"### {sl['slot']}｜{sl['paraName']}（预算：{sl['budget']}｜{sl['badge']}）",
            "",
            f"- **核心任务**：{sl['job']}",
            f"- **推荐逻辑粘合剂**：{' ／ '.join(f'`{c}`' for c in sl['connectors'])}",
            f"- **⚠️ 考场避坑**：{sl['watchOut']}",
            "",
        ]
        for pt in sl["patterns"]:
            lines += [
                f"#### {pt['name']}",
                f"- **零分号公式**：`{pt['formula']}`",
                f"- **适用题型**：{pt['fitFor']}",
                f"- **示范例句**：*{pt['exampleEn']}*",
                f"- **中文译文**：{pt['exampleZh']}",
                "",
            ]
    lines += [
        "---",
        "",
        "## 三、 12 大常用零分号高分句型「位置速查总表」",
        "",
        "| 句型名称 | 所属模块 | 最佳安排槽位 | 零分号公式 | 高频避坑 |",
        "| :--- | :---: | :---: | :--- | :--- |",
    ]
    for pm in bp["patternMatrix"]:
        lines.append(f"| **{pm['name']}** | {pm['category']} | **{pm['bestSlots']}** | `{pm['formula']}` | {pm['pitfall']} |")
    lines += ["", "---", "", "## 四、 3 篇 2026.6 真题 · S1–S10 零分号完整组装样板", ""]
    for sm in bp["liveSamples"]:
        lines += [
            f"### {sm['tag']}：{sm['title']}（{sm['wordCount']} 词）",
            f"> **原题首句**：*{sm['prompt']}*",
            f"- **语料库联动**：{sm['corpusLinks']}",
            f"- **审题架构要点**：{sm['fourCutTip']}",
            "",
        ]
        for p in sm["paragraphs"]:
            lines.append(f"**{p['label']}**")
            for s in p["sentences"]:
                lines.append(f"- **`[{s['slot']} · {s['role']}]`**（*{s['patternUsed']}*）：*{s['en']}*")
                lines.append(f"  - {s['zh']}")
            lines.append("")
    return "\n".join(lines)


def render_case_md(c: dict) -> str:
    fc = c["fourCuts"]
    lines = [
        f"# 手术台 TOP {c['rank']:02d}：{c['title']}（{c['exam']}）",
        "",
        f"> **考频定位**：{c['freqBadge']} ｜ **题型标签**：{c['typeTag']} ｜ **逻辑骨架**：{c['skeleton']} ｜ **范文字数**：{c['wordCount']} 词  ",
        f"> **语料库联动**：{c['corpusBridge']}",
        "",
        "---",
        "",
        "## 一、 真题原题呈现",
        "",
        f"> *{c['prompt']}*",
        "",
        "## 二、 2 分钟「四刀审题解剖」",
        "",
        f"- **第一刀 · 切限定词（Scope）**：{fc['scope']}",
        f"- **第二刀 · 切关系词（Relation）**：{fc['relation']}",
        f"- **第三刀 · 切隐含任务（Hidden Task）**：{fc['hiddenTask']}",
        f"- **第四刀 · 切语料映射（Corpus Mapping）**：{fc['corpusMapping']}",
        f"- **致命跑题雷区**：{fc['fatalTrap']}",
        f"- **14 分黄金定调**：{fc['goldenThesis']}",
        "",
        "## 三、 3 分钟考场极简草稿提纲",
        "",
    ]
    for item in c["threeMinOutline"]:
        lines.append(f"- {item}")

    lines += ["", "## 四、 14 分完整成品范文（纯净精读版）", ""]
    for p in c["paragraphs"]:
        joined = " ".join(s["en"] for s in p["sentences"])
        lines.append(f"> {joined}")
        lines.append(">")
    lines[-1] = f"> *({c['wordCount']} words)*"

    lines += ["", "## 五、 逐句「逻辑角色 X 光透视」与导师旁白", ""]
    for p in c["paragraphs"]:
        lines.append(f"### {p['label']}")
        lines.append("")
        for si, s in enumerate(p["sentences"], 1):
            pat_str = f" · 📐 `{s['patternUsed']}`" if s.get("patternUsed") else ""
            lines.append(f"{si}. **`[{s['role']}]`**{pat_str} *{s['en']}*")
            lines.append(f"   - **译文**：{s['zh']}")
            lines.append(f"   - **导师旁白**：{s['mentorNote']}")
        lines.append("")

    lines += ["## 六、 全篇连贯性 X 光链条（Cohesion X-Ray）", ""]
    for x in c["cohesionXray"]:
        lines.append(f"- {x}")
    lines.append("")

    if c.get("extraBonus"):
        eb = c["extraBonus"]
        lines += ["---", "", f"## 七、 {eb['title']}", ""]
        for step in eb["steps"]:
            lines.append(f"- {step}")
        lines.append("")

    return "\n".join(lines)


def build(check_only: bool = False) -> bool:
    payload, errors = load_and_validate()
    if errors:
        print(f"VALIDATION FOUND {len(errors)} ERROR(S):")
        for e in errors:
            print("  -", e)
        return False

    st = payload["stats"]
    print(
        f"VALIDATION PASSED! {st['cases']} real-exam cases ({st['annotatedSentences']} annotated sentences) | "
        f"{st['threeBandEssays']} three-band essays | {st['trapAtlas']} prompt traps | "
        f"{st['quizzes']} diagnostic quizzes | {st['skeletons']} skeletons | "
        f"{st['blueprintSlots']} blueprint slots ({st['blueprintPatterns']} zero-semicolon patterns, "
        f"{st['patternMatrix']} matrix formulas, {st['liveSamples']} live samples)"
    )
    for c in payload["cases"]:
        print(f"  TOP {c['rank']:02d} | {c['exam']} | {c['shortTitle']} | {c['wordCount']} words | {c['sentenceCount']} sents")

    if check_only:
        print("CHECK PASSED!")
        return True

    # Write all Markdown chapters
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    CASES_DIR.mkdir(parents=True, exist_ok=True)

    (DOCS_DIR / "00_课程总览与学习路线.md").write_text(render_overview_md(payload), encoding="utf-8")
    (DOCS_DIR / "01_阅卷老师30秒心理与同题三档解剖.md").write_text(render_grading_md(payload["grading"]), encoding="utf-8")
    (DOCS_DIR / "02_四刀审题法与10大跑题雷区排雷.md").write_text(render_four_cuts_md(payload["fourCuts"]), encoding="utf-8")
    (DOCS_DIR / "03_谋篇布局与流水级逻辑连贯心法.md").write_text(render_structure_md(payload["structure"]), encoding="utf-8")
    (DOCS_DIR / "03b_黄金10句逐句施工图与零分号句型大全.md").write_text(render_blueprint_md(payload["blueprint"]), encoding="utf-8")

    # Clean stale files in CASES_DIR if any
    for old in CASES_DIR.glob("*.md"):
        old.unlink()
    for c in payload["cases"]:
        (CASES_DIR / f"{c['fileSlug']}.md").write_text(render_case_md(c), encoding="utf-8")

    # Write compiled JSON & JS bundle
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "masterclass_data.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "masterclass_bundle.js").write_text(
        "window.CET6_MASTERCLASS = " + json.dumps(payload, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    print("ALL MASTERCLASS MARKDOWN & WEB BUNDLE ARTIFACTS BUILT SUCCESSFULLY!")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate & compile CET-6 WritingLab Masterclass.")
    parser.add_argument("--check", action="store_true", help="Validate only (CI mode).")
    args = parser.parse_args()
    if not build(check_only=args.check):
        raise SystemExit(1)
