"""主题配置驱动的规则预筛（1.8.1）：方向A细分A1–A5、B1–B4严格口径、语义混淆排除、决策与人工列分离。

用法：
    python screen_literature.py --input papers_unique.csv --config configs/topic.json --output-dir out/

边界：
- 只使用确定性规则与元数据/标题/摘要/片段文本，不使用 AI 模型；`ai_assisted` 为空表示未做AI判断。
- 输出仅为“拟纳入/拟排除/待定”规则建议，`human_decision` 留空，等待研究者最终裁决。
- B1 规则阶段最高只标“B1候选”：需同时具备教育文化娱乐分子、居民消费总支出分母、单独测度语义，
  且不与其他类别合并/不多类别并列；仍须全文核验后才能由研究者确认为 B1。
- 证据不足优先 `B待核验`/`待定`，不强行确认；所有判断保留理由、命中关键词和证据片段。
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from paper_search_common import configure_console, utc_now, write_csv
from search_pipeline import RAW_FIELDS, save_json
from screen_papers import infer_publication_type

RULE_VERSION = "1.8.1"

SCREEN_EXTRA_FIELDS = [
    "direction", "direction_basis", "income_role", "a_subtype", "a_subtype_basis",
    "b_category", "b_category_reason", "b_evidence_quote", "b_flags", "b_hit_keywords",
    "evidence_fields_used", "evidence_level",
    "data_type_signal", "method_signal", "variable_definition_signal",
    "proposed_decision", "decision_reason", "decision_basis",
    "ai_assisted", "human_decision", "human_reason", "human_reviewed_at",
]
DECISIONS = {"拟纳入", "拟排除", "待定"}
STRONG_B = {"B1候选", "B2候选", "B3理论支持", "B4候选"}
STRONG_A = {"A1", "A2", "A3"}

DEFAULT_TERMS = {
    "income_level_terms": ["household income", "disposable income", "per capita income", "resident income", "income level", "income growth",
                           "居民收入", "可支配收入", "人均可支配收入", "收入水平", "收入增长"],
    "income_structure_terms": ["收入结构", "收入构成", "收入来源", "工资性收入", "经营性收入", "财产性收入", "转移性收入",
                               "劳动收入", "四项收入", "收入来源结构", "income structure", "income composition", "income sources",
                               "sources of income", "wage income", "operating income", "property income", "transfer income", "earnings structure"],
    "income_distribution_terms": ["收入差距", "收入不平等", "收入分配", "income inequality", "income gap", "income distribution"],
    "income_mediator_terms": ["中介变量", "中介效应", "中介路径", "中介机制", "重要中介", "中介作用", "mechanism variable", "mediating variable",
                              "mediator", "mediating effect", "mediating role", "mechanism analysis", "机制分析", "传导机制", "传导路径"],
    "income_control_terms": ["控制变量", "异质性分组", "分组变量", "按收入分组", "分收入组", "不同收入组", "不同收入水平", "收入分组",
                             "收入水平异质性", "control variable", "control variables", "income group", "income groups", "income heterogeneity",
                             "heterogeneity by income", "grouped by income"],
    "income_core_terms": ["核心解释变量", "关键解释变量", "解释变量", "核心变量", "core explanatory variable", "key explanatory variable",
                          "explanatory variable", "independent variable"],
    "income_relation_cues": ["影响", "促进", "关系", "效应", "作用", "实证", "检验", "机制", "关联", "相关", "关联性", "correlation", "correlated",
                             "association", "linkage", "impact", "effect", "promote", "influence", "relationship", "relation", "determinant",
                             "evidence", "role", "link", "drivers"],
    "b1_total_consumption_terms": ["total consumption expenditure", "per capita total consumption", "total household consumption",
                                   "total consumption", "household consumption expenditure", "consumption expenditure total",
                                   "居民消费总支出", "消费总支出", "消费支出总额", "总消费支出", "家庭总消费", "居民总消费", "占居民总消费", "占家庭总消费"],
    "b1_combination_terms": ["+ healthcare", "+ medical", "and healthcare", "and health care", "combined with healthcare", "combined with medical",
                             "与医疗保健", "和医疗保健", "加上医疗保健", "与医疗支出", "和医疗支出", "医疗保健支出合计", "教育文化娱乐支出与医疗保健",
                             "服务消费（教育", "服务消费(教育", "education, culture and entertainment + healthcare", "education culture and entertainment + healthcare"],
    "b1_income_denominator_terms": ["disposable income", "household income", "income share", "share of income", "占收入", "收入比重", "占可支配收入",
                                    "收入的比例", "of income"],
    "b1_measure_terms": ["as the indicator", "as an indicator", "as a proxy", "proxy for", "measure of", "measures consumption", "measured by",
                         "measure consumption", "indicator of", "indicator for", "used to measure", "measure consumption upgrading",
                         "衡量消费", "测度消费", "作为消费", "作为衡量", "作为测度", "代理变量", "升级指标", "测度指标", "度量", "指标"],
    "b1_multi_category_terms": ["八大类", "七类消费", "七类支出", "各类消费", "八类消费", "一平两降三升", "multiple categories", "eight categories",
                                "eight major categories", "consumption categories", "categories of consumption", "食品支出", "衣着支出",
                                "居住支出", "交通与通讯", "交通通信支出", "医疗保健支出", "八大类消费支出", "eight categories of consumption"],
    "b2_combined_measure_terms": ["发展享受型消费", "发展型和享受型消费", "发展型与享受型消费", "发展型享受型消费", "生存型与发展型消费",
                                  "生存型消费", "发展型消费", "享受型消费", "development and enjoyment consumption",
                                  "development- and enjoyment-oriented", "development-oriented and enjoyment-oriented",
                                  "development and enjoyment-oriented consumption", "developmental-type and enjoyment-type",
                                  "development-type and enjoyment-type"],
    "b3_theory_terms": ["engel curve", "engel law", "engel's law", "engel coefficient", "demand system", "almost ideal demand system",
                        "aids", "quaids", "eles", "expenditure elasticity", "income elasticity", "hierarchy of needs", "maslow",
                        "恩格尔系数", "恩格尔定律", "恩格尔曲线", "需求层次", "支出弹性", "收入弹性", "需求系统"],
    "b4_composite_terms": ["comprehensive index", "composite index", "composite indicator", "entropy", "indicator system", "index system",
                           "weighted", "weighting", "entropy weight", "comprehensive evaluation", "综合指标", "综合指数", "指标体系", "熵值法",
                           "熵权法", "主成分", "加权", "权重", "加权平均", "综合评价"],
    "non_household_education_terms": ["higher education", "student-level", "student level", "student outcomes", "students",
                                      "school facilities", "educational facilities", "government education expenditure",
                                      "public education spending", "education fiscal expenditure", "高校", "大学生", "学生层面", "学生结果",
                                      "学校设施", "教育设施", "政府教育支出", "财政教育支出", "公共教育支出", "教育财政支出"],
    "government_education_fiscal_terms": ["government education expenditure", "public education spending", "education fiscal expenditure",
                                          "政府教育支出", "财政教育支出", "公共教育支出", "教育财政支出"],
    "household_education_spending_terms": ["household education expenditure", "household education spending", "家庭教育支出", "居民教育支出", "家庭文教娱乐支出"],
    "household_consumption_context_terms": ["household consumption", "rural household", "urban household", "resident consumption",
                                             "household expenditure", "居民消费", "家庭消费", "农村居民", "城镇居民", "住户消费", "居民家庭"],
}
def terms(criteria, key):
    value = criteria.get(key)
    if value is None:
        return list(DEFAULT_TERMS.get(key, []))
    return value


def contains_term(evidence, term):
    term = str(term or "").casefold().strip()
    if not term:
        return False
    if term.isascii():
        pattern = r"(?<![a-z0-9])" + r"\s+".join(map(re.escape, term.split())) + r"(?![a-z0-9])"
        return re.search(pattern, evidence) is not None
    return term in evidence


def matched_terms(evidence, term_list):
    seen, out = set(), []
    for term in term_list or []:
        if term not in seen and contains_term(evidence, term):
            seen.add(term)
            out.append(term)
    return out


def split_sentences(text):
    return [part.strip() for part in re.split(r"[。.!?！？;\n；]+", text) if part.strip()]


def first_sentence(evidence, term_list):
    for sentence in split_sentences(evidence):
        hits = matched_terms(sentence, term_list)
        if hits:
            return sentence[:400], hits
    return "", []


MULTI_EXPLICIT_CUES = ["八大类", "七类", "八类", "各类", "一平两降三升", "multiple categories", "eight categories",
                       "eight major categories", "consumption categories", "categories of consumption", "multiple consumption categories"]
MULTI_CATEGORY_WORDS = ["食品支出", "衣着支出", "居住支出", "交通与通讯", "交通通信支出", "医疗保健支出"]


def multi_category_hits(sentence, multi_terms):
    """多类别线索：显式“八大类/各类/一平两降三升”等，或同句至少两类具体消费类别。"""
    hits = matched_terms(sentence, multi_terms)
    explicit = [h for h in hits if any(cue in h.lower() for cue in MULTI_EXPLICIT_CUES) or any(cue in h for cue in MULTI_EXPLICIT_CUES)]
    if explicit:
        return hits
    category_hits = [h for h in hits if h in MULTI_CATEGORY_WORDS or h not in MULTI_EXPLICIT_CUES]
    # 只有具体类别词≥2 才算多类别并列（单独“医疗保健支出”可能只是合并分子的一部分）
    concrete = [h for h in category_hits if any(w.lower() in h.lower() for w in ["食品", "衣着", "居住", "交通", "医疗", "food", "clothing", "housing", "medical", "transport"])]
    return hits if len(set(concrete)) >= 2 else []


def detect_data_type(evidence):
    signals = []
    for label, term_list in [
        ("省级面板/panel-provincial", ["provincial panel", "province-level panel", "省级面板", "省际面板"]),
        ("面板/panel", ["panel data", "panel regression", "面板数据", "面板模型"]),
        ("截面/cross-section", ["cross-sectional", "cross section", "截面数据"]),
        ("时间序列/time-series", ["time series", "时间序列"]),
        ("调查数据/survey", ["survey data", "household survey", "微观调查", "住户调查", "CFPS", "CHFS", "CGSS", "CLDS"]),
    ]:
        if matched_terms(evidence, term_list):
            signals.append(label)
    return ";".join(signals) if signals else "未从摘要识别"


def detect_method(evidence):
    signals = []
    for label, term_list in [
        ("双向固定效应/two-way FE", ["two-way fixed effects", "two-way fixed effect", "双向固定效应"]),
        ("固定效应/FE", ["fixed effects", "fixed effect", "固定效应"]),
        ("工具变量/IV", ["instrumental variable", "2sls", "工具变量"]),
        ("双重差分/DID", ["difference-in-differences", "difference in differences", "did", "双重差分"]),
        ("需求系统/AIDS/QUAIDS", ["demand system", "aids", "quaids", "需求系统"]),
        ("分位数/quantile", ["quantile", "分位数"]),
        ("中介/mediation", ["mediation", "mediating effect", "中介效应", "中介模型"]),
        ("空间计量/spatial", ["spatial econometric", "spatial durbin", "空间计量", "空间杜宾"]),
        ("熵值/综合指数/entropy-index", ["entropy method", "entropy weight", "entropy value", "entropy index", "熵值法", "熵权法", "综合指数", "指标体系"]),
    ]:
        if matched_terms(evidence, term_list):
            signals.append(label)
    return ";".join(signals) if signals else "未从摘要识别"


def detect_variable_definition(evidence):
    term_list = ["core explanatory variable", "dependent variable", "explained variable", "被解释变量", "核心解释变量", "解释变量", "代理变量", "衡量", "测度", "占比", "share of"]
    if matched_terms(evidence, term_list):
        return "摘要提及变量/指标定义（需全文核对公式与口径）"
    return "未从摘要识别"


def _income_word_in(sentence):
    return bool(re.search(r"(收入|income|wage|earnings|transfer)", sentence))


def detect_income_subtype(evidence, title, criteria):
    """返回 dict: is_a, subtype, basis, income_role, flags。A1–A5 由通用上下文/变量角色规则判定。"""
    income_level = terms(criteria, "income_level_terms")
    income_structure = terms(criteria, "income_structure_terms")
    income_dist = terms(criteria, "income_distribution_terms")
    a_income_terms = criteria.get("a_income_terms") or []
    consumption_terms = criteria.get("a_consumption_terms") or []
    control_terms = terms(criteria, "income_control_terms")
    core_terms = terms(criteria, "income_core_terms")
    relation_cues = terms(criteria, "income_relation_cues")
    # 异质性/分组短语也视为收入相关线索（仅用于 A4 识别，不单独扩大 A 到核心解释变量）
    group_terms = [t for t in control_terms if any(k in t for k in ["组", "group", "不同收入水平", "异质性"])]
    all_income_terms = list(dict.fromkeys(list(a_income_terms) + income_level + income_structure + income_dist + group_terms))
    title_l = str(title or "").casefold()
    income_hits = matched_terms(evidence, all_income_terms)
    cons_hits = matched_terms(evidence, consumption_terms)
    is_a = bool(income_hits and cons_hits)
    flags = []
    if not is_a:
        return {"is_a": False, "subtype": "", "basis": "", "income_role": "", "flags": []}

    title_income = matched_terms(title_l, all_income_terms)
    title_cons = matched_terms(title_l, consumption_terms)
    title_core = bool(title_income and title_cons and matched_terms(title_l, relation_cues))
    sentences = split_sentences(evidence)

    mediator_sentence = ""
    for s in sentences:
        if not _income_word_in(s):
            continue
        if matched_terms(s, terms(criteria, "income_mediator_terms")):
            # 需体现“收入作为机制/中介路径”，而非“X 通过某方式直接影响 Y”
            if re.search(r"(收入|income).{0,24}(中介|mediator|mediating)|(中介|mediating|mediator).{0,24}(收入|income)", s) or \
               matched_terms(s, ["中介变量", "中介效应", "中介路径", "中介机制", "重要中介", "mediating variable", "mediating effect", "mediator", "mechanism variable"]):
                mediator_sentence = s
                break
        if re.search(r"(通过|through|by raising|by increasing).{0,40}(收入|income).{0,40}(促进|推动|提升|提高|影响|promote|increase|improve|affect)", s):
            mediator_sentence = s
            break
        if matched_terms(s, ["mechanism", "机制", "渠道", "路径", "channel"]) and re.search(r"(通过|through|by raising|by increasing).{0,30}(收入|income)", s):
            mediator_sentence = s
            break

    core_sentence = ""
    for s in sentences:
        if _income_word_in(s) and matched_terms(s, core_terms):
            core_sentence = s
            break

    control_sentence = ""
    for s in sentences:
        if _income_word_in(s) and matched_terms(s, control_terms):
            control_sentence = s
            break

    structure_hits = matched_terms(evidence, income_structure)
    level_hits = matched_terms(evidence, income_level)
    dist_hits = matched_terms(evidence, income_dist)
    relation_anywhere = bool(matched_terms(title_l, relation_cues) or matched_terms(evidence, relation_cues))
    explicit_core_income = core_sentence and (structure_hits or level_hits or dist_hits or matched_terms(core_sentence, all_income_terms))

    if mediator_sentence and not title_core:
        subtype, basis = "A3", f"收入作为中介/机制变量线索：{mediator_sentence[:120]}"
    elif mediator_sentence and title_core and not explicit_core_income:
        # 题名本身是收入→消费，且摘要另有收入中介语句时，以题名核心关系优先（避免把核心解释变量误降为中介）
        subtype, basis = ("A2" if structure_hits else "A1"), "题名显示收入与消费结构升级关系；摘要另有机制表述"
    elif explicit_core_income:
        if structure_hits:
            subtype, basis = "A2", f"摘要明示收入为核心解释变量且含收入结构/来源词：{','.join(structure_hits[:4])}"
        elif level_hits:
            subtype, basis = "A1", f"摘要明示收入为核心解释变量且含收入水平/增长词：{','.join(level_hits[:4])}"
        elif dist_hits:
            subtype, basis = "A5", f"摘要明示收入相关但仅见收入差距/分配词：{','.join(dist_hits[:3])}"
        else:
            subtype, basis = "A5", "摘要明示收入为核心解释变量，但未能区分收入水平/收入结构/收入来源"
    elif control_sentence and not title_core:
        subtype, basis = "A4", f"收入仅出现在控制变量/异质性分组语境：{control_sentence[:120]}"
    elif title_core:
        if structure_hits:
            subtype, basis = "A2", f"题名同时含收入结构/来源词（{','.join(title_income[:3])}）与消费结构升级关系词"
        elif level_hits:
            subtype, basis = "A1", f"题名同时含收入水平/增长词（{','.join(title_income[:3])}）与消费结构升级关系词"
        elif dist_hits:
            subtype, basis = "A5", f"题名涉及收入差距/分配与消费结构（{','.join(dist_hits[:3])}），非收入水平/结构核心解释变量"
        else:
            subtype, basis = "A5", "题名含收入与消费结构，但无法区分收入水平/结构/来源"
    elif structure_hits and relation_anywhere and not dist_hits:
        subtype, basis = "A2", f"摘要含收入结构/来源词（{','.join(structure_hits[:4])}）及消费结构关系表述"
    elif level_hits and relation_anywhere and not dist_hits:
        subtype, basis = "A1", f"摘要含收入水平/增长词（{','.join(level_hits[:4])}）及消费结构关系表述"
    elif dist_hits:
        subtype, basis = "A5", f"仅见收入差距/分配相关词（{','.join(dist_hits[:3])}），收入具体角色不明确"
    else:
        subtype, basis = "A5", "同时出现收入相关词与消费结构词，但收入角色（水平/结构/来源/中介/控制）不明确"

    if subtype == "A3":
        role = "中介变量(摘要明示)" if matched_terms(mediator_sentence, ["中介变量", "mediator", "中介效应"]) else "中介/机制变量(摘要线索)"
    elif subtype == "A4":
        role = "控制变量/异质性分组(摘要线索)"
    elif subtype in ("A1", "A2") and explicit_core_income:
        role = "核心解释变量(摘要明示)"
    elif subtype in ("A1", "A2"):
        role = "核心解释变量(题名/摘要关系线索)"
    else:
        role = "待全文核验"
    flags.append(f"A_subtype_{subtype}")
    return {"is_a": True, "subtype": subtype,
            "basis": f"{subtype}：{basis}；收入命中词={','.join(income_hits[:5])}；消费结构词={','.join(cons_hits[:4])}",
            "income_role": role, "flags": flags}


def classify_b(evidence, criteria):
    """返回 (category, reason, quote, flags, hit_keywords)。B1 需分子/分母/单独测度/无合并/无多类别。"""
    edu_terms = criteria.get("b1_education_terms") or []
    share_terms = criteria.get("b1_share_terms") or []
    upgrade_terms = criteria.get("b1_upgrade_terms") or []
    measure_terms = terms(criteria, "b1_measure_terms")
    total_terms = terms(criteria, "b1_total_consumption_terms")
    combo_terms = terms(criteria, "b1_combination_terms")
    income_denom_terms = terms(criteria, "b1_income_denominator_terms")
    multi_terms = terms(criteria, "b1_multi_category_terms")
    b2_terms = criteria.get("b2_terms") or []
    b3_terms = terms(criteria, "b3_theory_terms")
    b4_terms = terms(criteria, "b4_composite_terms")
    combined_terms = terms(criteria, "b2_combined_measure_terms")

    flags, hit_keywords = [], []
    b1_quote = ""
    b2_sentence_reason = []
    b2_quote = ""

    def add_hits(items):
        for item in items:
            if item and item not in hit_keywords:
                hit_keywords.append(item)

    for sentence in split_sentences(evidence):
        edu = matched_terms(sentence, edu_terms)
        share = matched_terms(sentence, share_terms)
        upgrade = matched_terms(sentence, upgrade_terms)
        measure = matched_terms(sentence, measure_terms)
        total = matched_terms(sentence, total_terms)
        combo = matched_terms(sentence, combo_terms)
        income_denom = matched_terms(sentence, income_denom_terms)
        multi = multi_category_hits(sentence, multi_terms)
        if edu and share and (upgrade or measure):
            add_hits(edu + share + (upgrade[:2] or measure[:2]) + total[:2] + combo[:2] + multi[:2])
            blocked = []
            if combo:
                blocked.append("B2_combined_numerator")
                b2_sentence_reason.append("分子为教育文化娱乐与医疗/其他类别合并支出，与单列Y2口径不同")
            if multi:
                blocked.append("B2_multi_category")
                b2_sentence_reason.append("多类别消费支出占比/结构描述，教育文化娱乐仅为其中一项")
            if income_denom:
                blocked.append("B2_income_denominator")
                b2_sentence_reason.append("分母可能为收入而非居民消费总支出")
            if not total:
                blocked.append("B1_missing_total_consumption_denominator")
            if not measure:
                blocked.append("B1_missing_explicit_measure")
            if not blocked:
                b1_quote = sentence[:400]
                flags.append("B1_sentence_candidate")
                break
            else:
                flags.extend(blocked)
                if not b2_quote:
                    b2_quote = sentence[:400]

    edu_any = matched_terms(evidence, edu_terms)
    share_any = matched_terms(evidence, share_terms)
    upgrade_any = matched_terms(evidence, upgrade_terms)
    b2_any = matched_terms(evidence, b2_terms)
    theory_any = matched_terms(evidence, b3_terms)
    composite_any = matched_terms(evidence, b4_terms)
    combined_any = matched_terms(evidence, combined_terms)
    multi_any = []
    for _sentence in split_sentences(evidence):
        for _hit in multi_category_hits(_sentence, multi_terms):
            if _hit not in multi_any:
                multi_any.append(_hit)
    add_hits(edu_any[:4] + share_any[:2] + b2_any[:4] + theory_any[:4] + composite_any[:4] + combined_any[:4] + multi_any[:3])

    if b1_quote:
        return ("B1候选",
                "句级共现且满足严格B1候选条件：分子=教育文化娱乐支出，分母=居民消费总支出，单列作为消费升级测度（未与其他类别合并、非多类别并列）；仍须全文核实公式/页码后才能定为B1",
                b1_quote, flags, hit_keywords)

    if composite_any and (edu_any or b2_any):
        quote = b2_quote or first_sentence(evidence, composite_any + edu_any)[0]
        flags.append("B4_composite_with_education")
        return ("B4候选", f"综合指数/加权指标/熵值法语境中包含教育文化娱乐支出（命中：{','.join(composite_any[:3])}），属于背景支持，非单列Y2", quote, flags, hit_keywords)

    b2_reasons = list(dict.fromkeys(b2_sentence_reason))
    b2_sentence_hit = False
    if not b2_quote:
        for sentence in split_sentences(evidence):
            if matched_terms(sentence, edu_terms + b2_terms) and matched_terms(sentence, share_terms + ["份额"]):
                b2_quote = sentence[:400]
                b2_sentence_hit = True
                break
    if b2_reasons:
        flags.append("B2_education_share_non_strict")
        if not b2_quote:
            b2_quote = first_sentence(evidence, edu_any + b2_any + combined_any)[0]
        return ("B2候选", "相近测度：" + "；".join(b2_reasons), b2_quote, flags, hit_keywords)
    if b2_sentence_hit:
        flags.append("B2_education_share_without_strict_B1_sentence")
        tail = f"；同时命中B3理论/方法线索（{','.join(theory_any[:3])}），可作为理论支持参考" if theory_any else ""
        return ("B2候选", "句内出现教育文化娱乐/文化消费/教育支出与占比词（命中：" + "；".join(hit_keywords[:8]) + "），但未满足严格B1（缺少居民消费总支出分母或单列测度证据），属相近测度" + tail, b2_quote, flags, hit_keywords)
    if combined_any and (share_any or matched_terms(evidence, ["占", "比重", "占比", "share", "proportion", "ratio", "份额"])):
        quote = b2_quote or first_sentence(evidence, combined_any)[0]
        flags.append("B2_combined_consumption_measure")
        tail = f"；同时命中B3理论/方法线索（{','.join(theory_any[:3])}），可作为理论支持参考" if theory_any else ""
        return ("B2候选", f"采用发展享受型/生存发展型等合并消费类别占比（命中：{','.join(combined_any[:3])}），口径与单列教育文化娱乐占比不同，属相近测度" + tail, quote, flags, hit_keywords)
    if edu_any and multi_any:
        quote = b2_quote or first_sentence(evidence, edu_any + multi_any)[0]
        flags.append("B2_multi_category_education")
        tail = f"；同时命中B3理论/方法线索（{','.join(theory_any[:3])}），可作为理论支持参考" if theory_any else ""
        return ("B2候选", f"多类别消费支出/结构分析中包含教育文化娱乐（命中：{','.join(multi_any[:3])}），教育文化娱乐占比只是多个维度之一" + tail, quote, flags, hit_keywords)
    if theory_any:
        quote = first_sentence(evidence, theory_any)[0]
        flags.append("B3_theory_terms")
        return ("B3理论支持", f"明确出现需求层次/支出弹性/恩格尔定律/需求系统等理论或方法依据（命中：{','.join(theory_any[:4])}）；非直接测度依据", quote, flags, hit_keywords)
    if edu_any or b2_any or combined_any:
        quote = first_sentence(evidence, edu_any + b2_any + combined_any)[0]
        flags.append("B_weak_evidence_pending")
        return ("B待核验", "出现教育/文化/娱乐消费或合并消费指标线索，但缺少同句占比/分母/理论或综合指标充分证据，证据不足待核验", quote, flags, hit_keywords)
    return ("非B/未识别", "未识别到教育文化娱乐支出作为消费结构升级测度或相关理论/方法线索", "", flags, hit_keywords)


def classify_row(row, config):
    criteria = config.get("criteria", {})
    if not config.get("confirmed_by_user"):
        return {"proposed_decision": "待定", "decision_reason": "研究者尚未确认主题与纳排标准，全部标待定。",
                "direction": "", "b_category": "待定", "b_category_reason": "标准未确认",
                "decision_basis": "未确认的标准，不自动纳排"}
    title = str(row.get("title") or "")
    abstract = str(row.get("abstract") or "")
    snippet = str(row.get("snippet") or "")
    keywords = str(row.get("keywords") or "")
    evidence = " ".join([title, abstract, snippet, keywords]).casefold()
    used = ",".join(label for label, value in [("title", title), ("abstract", abstract), ("snippet", snippet), ("keywords", keywords)] if value.strip())
    evidence_level = "B(含摘要)" if abstract.strip() else ("C(题录/片段)" if (snippet.strip() or title.strip()) else "C(仅题录)")

    year_match = re.search(r"(19|20)\d{2}", str(row.get("year") or ""))
    year = int(year_match.group(0)) if year_match else None
    min_year = criteria.get("min_year")
    max_year = criteria.get("max_year")
    theory_markers = criteria.get("theory_markers", [])
    empirical_markers = criteria.get("empirical_markers", [])
    is_theory_only = bool(matched_terms(evidence, theory_markers)) and not matched_terms(evidence, empirical_markers)
    kind = infer_publication_type(row)

    topic_en = matched_terms(evidence, criteria.get("topic_any", []))
    topic_zh = matched_terms(evidence, criteria.get("topic_any_zh", []))
    topic_hits = topic_en + topic_zh

    income_res = detect_income_subtype(evidence, title, criteria)
    is_a = income_res["is_a"]
    a_subtype = income_res["subtype"]
    a_basis = income_res["basis"]
    income_role_text = income_res["income_role"]

    semantic_confusion = matched_terms(evidence, terms(criteria, "non_household_education_terms"))
    household_context = matched_terms(evidence, terms(criteria, "household_consumption_context_terms"))
    blocked_semantic = bool(semantic_confusion and not household_context)
    gov_fiscal = matched_terms(evidence, terms(criteria, "government_education_fiscal_terms"))
    household_edu = matched_terms(evidence, terms(criteria, "household_education_spending_terms"))

    b_category, b_reason, b_quote, b_flags, b_hits = classify_b(evidence, criteria)
    if blocked_semantic:
        b_category, b_reason, b_quote, b_flags = "非B/未识别", f"语义混淆排除：出现高等教育/学生结果/教育财政等非居民消费语境词（{','.join(semantic_confusion[:3])}）且缺少居民家庭消费语境，不判为B", "", b_flags + ["semantic_nonhousehold_education"]
        if not is_a:
            a_subtype, a_basis, income_role_text = "", "", ""
    elif gov_fiscal and not household_edu and b_category != "非B/未识别":
        b_category, b_reason, b_quote, b_flags = "非B/未识别", f"公共教育财政语境（{','.join(gov_fiscal[:3])}）不能当作居民家庭教育文化娱乐支出或Y2占比，不判为B1–B4", "", b_flags + ["semantic_government_education_fiscal"]
    # B待核验只是弱线索，不强行计入方向B；仍保留 b_category 供人工复核。
    is_b = b_category in STRONG_B

    direction = ""
    if is_a and is_b:
        direction = "A+B"
    elif is_a:
        direction = "A"
    elif is_b:
        direction = "B"
    direction_basis = ""
    if is_a:
        direction_basis = a_basis
    if is_b:
        direction_basis = (direction_basis + "；" if direction_basis else "") + f"口径={b_category}"

    signals = {
        "data_type_signal": detect_data_type(evidence),
        "method_signal": detect_method(evidence),
        "variable_definition_signal": detect_variable_definition(evidence),
        "income_role": income_role_text if is_a else "",
        "a_subtype": a_subtype if is_a else "",
        "a_subtype_basis": a_basis if is_a else "",
        "evidence_fields_used": used,
        "evidence_level": evidence_level,
        "b_flags": ";".join(dict.fromkeys(b_flags)),
        "b_evidence_quote": b_quote,
        "b_hit_keywords": ";".join(b_hits[:16]),
    }
    base = {"direction": direction, "direction_basis": direction_basis, "b_category": b_category,
            "b_category_reason": b_reason, **signals,
            "decision_basis": f"确定性规则 v{RULE_VERSION}（元数据/标题/摘要文本），非人工审阅，未核全文；最终纳排由研究者决定"}

    # 1) 类型与年份硬规则
    if kind in criteria.get("excluded_types", []):
        return {**base, "proposed_decision": "拟排除", "decision_reason": f"元数据出版类型 {kind} 属于排除类型。"}
    if year is None:
        return {**base, "proposed_decision": "待定", "decision_reason": "缺少可核验年份，不能应用年份范围规则。"}
    if min_year and year < min_year:
        if is_theory_only and criteria.get("allow_older_theory", True):
            pass
        else:
            return {**base, "proposed_decision": "拟排除",
                    "decision_reason": f"元数据年份 {year} 早于实证优先下限 {min_year}，且未识别为经典理论/方法基础研究。"}
    if max_year and year > max_year:
        return {**base, "proposed_decision": "拟排除", "decision_reason": f"元数据年份 {year} 晚于上限 {max_year}。"}

    # 2) 语义混淆：仅在无方向A且未匹配消费结构主题时作为排除（避免误伤含 university 等隶属/背景词的A方向文献）
    if blocked_semantic and not is_a and not topic_hits:
        return {**base, "proposed_decision": "拟排除",
                "decision_reason": f"语义混淆排除：出现{','.join(semantic_confusion[:3])}等非居民家庭消费语境且缺少居民消费语境；不能仅因教育/文化/支出词认定为相关研究或B方向。"}

    # 3) 主题
    if not topic_hits:
        if abstract.strip():
            return {**base, "proposed_decision": "拟排除", "decision_reason": "标题与完整摘要均未匹配消费结构主题词（仅规则建议，需抽查误排）。"}
        return {**base, "proposed_decision": "待定", "decision_reason": "标题未匹配主题词且缺少摘要，无法确认相关性。"}

    # 4) 明显无关语境（企业消费/营业收入/政府教育财政等）
    offtopic = matched_terms(evidence, criteria.get("offtopic_exclude_markers", []))
    context = matched_terms(evidence, criteria.get("topic_context_any", []))
    if offtopic and not context:
        return {**base, "proposed_decision": "拟排除", "decision_reason": "出现企业/生产性消费/政府教育财政等无关语境且缺少居民消费语境。"}

    # 5) 方向与证据充分性
    a_strong = is_a and a_subtype in STRONG_A
    b_strong = b_category in STRONG_B
    if direction:
        if a_strong or b_strong:
            parts = []
            if is_a:
                parts.append(f"方向A细分 {a_subtype}（{income_role_text}）")
            if b_strong:
                parts.append(f"方向B {b_category}")
            if b_category == "B1候选":
                parts.append("B1仅为句级候选，必须取全文核实分子/分母/口径后才能定为B1")
            reason = "；".join(parts) + "。"
            if not abstract.strip():
                reason += " 仅有题录/片段证据，需获取摘要或全文。"
            return {**base, "proposed_decision": "拟纳入", "decision_reason": reason}
        if is_a and a_subtype in ("A4", "A5"):
            return {**base, "proposed_decision": "待定",
                    "decision_reason": f"方向A细分 {a_subtype}：{a_subtype_reason(a_subtype)}；证据不足，优先待定，需人工核对摘要/全文确定收入角色与相关性。"}
        if b_category == "B待核验":
            return {**base, "proposed_decision": "待定", "decision_reason": "方向B证据不足（B待核验）：出现教育/文化/娱乐或合并消费指标线索，但缺少占比/分母/理论/综合指标充分证据，优先待定。"}
        return {**base, "proposed_decision": "待定", "decision_reason": "匹配主题但方向/证据角色不明确，需人工判断。"}
    return {**base, "proposed_decision": "待定", "decision_reason": "匹配消费结构主题词，但未识别到方向A收入词或方向B口径/理论线索，需人工判断。"}


def a_subtype_reason(subtype):
    return {
        "A1": "仅识别为收入水平/增长作为核心解释变量但证据不足",
        "A2": "仅识别为收入结构/来源作为核心解释变量但证据不足",
        "A3": "收入仅作为中介/机制变量",
        "A4": "收入仅作为控制变量或异质性分组变量，非核心解释变量",
        "A5": "收入相关但具体角色不明确",
    }.get(subtype, "")


def screen(input_path, config, output_dir):
    import csv
    with Path(input_path).open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    decisions = []
    for row in rows:
        verdict = classify_row(row, config)
        record = {key: row.get(key, "") for key in list(RAW_FIELDS) + ["sources", "history_status", "matched_pool_ids", "version_relations", "suspected_duplicates"]}
        record.update({field: "" for field in SCREEN_EXTRA_FIELDS})
        record.update(verdict)
        record.update({"ai_assisted": "", "human_decision": "", "human_reason": "", "human_reviewed_at": ""})
        decisions.append(record)
    fields = list(RAW_FIELDS) + ["sources", "history_status", "matched_pool_ids", "version_relations", "suspected_duplicates"] + SCREEN_EXTRA_FIELDS
    write_csv(out / "screening_rules.csv", decisions, fields)

    summary = {
        "generated_at": utc_now(),
        "rule_version": RULE_VERSION,
        "criteria_id": config.get("id", "unconfirmed"),
        "confirmed_by_user": bool(config.get("confirmed_by_user")),
        "input_papers": len(decisions),
        "proposed_decisions": {label: sum(1 for r in decisions if r["proposed_decision"] == label) for label in sorted(DECISIONS)},
        "directions": dict(Counter(r["direction"] or "未分类" for r in decisions)),
        "a_subtypes": dict(Counter(r.get("a_subtype") or "未分类/非A" for r in decisions if r.get("a_subtype") or r["direction"] not in ("A", "A+B"))),
        "b_categories": dict(Counter(r["b_category"] for r in decisions)),
        "evidence_levels": dict(Counter(r["evidence_level"] for r in decisions)),
        "history_status": dict(Counter(r.get("history_status", "") or "未标记" for r in decisions)),
        "ai_assisted_count": sum(1 for r in decisions if r.get("ai_assisted")),
        "human_reviewed_count": sum(1 for r in decisions if r.get("human_decision")),
        "note": "以上为规则建议，不含AI辅助判断，也不是人工审阅结论；human_decision 全为空；B1候选不等于已证实的B1。",
    }
    save_json(out / "screening_summary.json", summary)

    lines = [
        "# 规则预筛汇总", "",
        f"- 规则版本：v{RULE_VERSION}",
        f"- 生成时间：{summary['generated_at']}",
        f"- 标准编号：`{summary['criteria_id']}`；研究者确认：{summary['confirmed_by_user']}",
        f"- 输入：{summary['input_papers']} 篇去重后文献（含历史重复标记）",
        "- 性质：确定性规则建议；`ai_assisted` 列为空（未使用AI判断）；`human_decision` 列为空（未冒充人工审阅）。",
        "", "## 规则建议分布", "", "| 建议 | 数量 |", "|---|---:|",
    ]
    for label in sorted(DECISIONS):
        lines.append(f"| {label} | {summary['proposed_decisions'].get(label, 0)} |")
    lines += ["", "## 方向分布", "", "| 方向 | 数量 |", "|---|---:|"]
    for key, value in sorted(summary["directions"].items()):
        lines.append(f"| {key} | {value} |")
    lines += ["", "## 方向A细分（A1–A5）", "", "| 细分 | 数量 |", "|---|---:|"]
    for key, value in sorted(summary["a_subtypes"].items()):
        lines.append(f"| {key} | {value} |")
    lines += ["", "## B口径分类（规则候选）", "", "| 分类 | 数量 |", "|---|---:|"]
    for key, value in sorted(summary["b_categories"].items()):
        lines.append(f"| {key} | {value} |")
    lines += [
        "", "## 关键边界", "",
        "- `B1候选` 仅表示句级同时满足：分子=教育文化娱乐支出、分母=居民消费总支出、单列作为消费升级测度，且无合并/多类别/收入分母冲突；仍必须取全文核对公式、分母与页码后才能定为 B1。",
        "- `B2候选` 为相近测度（教育支出占比、文化娱乐消费占比、教育+医疗等合并占比、多类别消费占比分析、发展享受型合并占比等）；`B3理论支持` 仅限恩格尔/需求层次/支出弹性/需求系统等实质理论方法；`B4候选` 为综合指标/加权指标中包含该支出。",
        "- `B待核验` 表示存在B相关弱线索但证据不足；`非B/未识别` 表示无B线索或语义混淆排除（如高等教育设施/学生结果、政府教育财政支出等非居民家庭消费语境）。",
        "- 方向A细分：A1收入水平核心解释变量；A2收入结构/特定来源核心解释变量；A3中介/机制；A4仅控制变量/异质性分组；A5角色不明确。A4/A5优先待定而非拟纳入。",
        "- 若没有 `B1候选` 或全文核实失败，应如实写“未找到直接支持 Y2 口径的 B1 文献”。",
        "- 完整逐篇理由、命中关键词、证据片段见 `screening_rules.csv`；阳性/拟纳入文献需人工复核。",
    ]
    (out / "screening_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="主题配置驱动的规则预筛（方向A细分A1-A5、B1-B4严格口径、建议与人工列分离）")
    parser.add_argument("--input", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    summary = screen(args.input, config, args.output_dir)
    print(json.dumps({k: summary[k] for k in ["rule_version", "input_papers", "proposed_decisions", "directions", "a_subtypes", "b_categories"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
