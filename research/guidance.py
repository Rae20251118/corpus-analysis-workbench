"""Keep annotation decisions in ordinary conversation, separate from corpus data."""
import re

from .markers import Layer, annotation_task
from .patterns import action_request


def annotation_intent(q):
    if re.search(r"什么是|如何标注|怎样标注|怎么标注|what is|how (?:do|can) I", q, re.I):
        return False
    return (annotation_task(q) and action_request(q)) or bool(re.search(
        r"(?:帮我|请|我想|能否|给我).{0,35}(?:逐句标注|标注一下|标记每个|帮我标注)|"
        r"(?:帮我|请|想看看|想研究|分析|找出|看看|材料里|语料中|逐句).{0,40}"
        r"(?:作者的?立场|作者的?态度|表达不确定|话语立场|支持还是反对|谁在说话|推测语气|情感倾向)"
        r"|(?:分析|研究|看看|想知道|判断|找出).{0,35}(?:立场|态度|语气|言据性|信息来源|多声介入)"
        r"|\b(?:identify|analyze|analyse|compare)\b.{0,40}\b(?:stance|attitude|hedging|evidence markers)\b"
        r"|\b(?:classify|code|tag)\b.{0,45}\b(?:utterances?|sentences?|stance|attitude)\b", q, re.I))


def new_request(q):
    return bool(re.search(
        r"换个(?:问题|研究)|另一个问题|新任务|取消标注|不要标注|不标了|词频|搭配分析|关键词|"
        r"^(?:现在|接下来|另外)?(?:请|帮我)?(?:重新|另外)?(?:逐句标注|分析一下|分析这|我要标注|我想标注)|"
        r"\b(?:kwic|word frequenc\w*|new task|cancel|stop annotating)\b|^(?:请|帮我)?(?:计算|导出|检索|查找)",
        q, re.I))


def refinement(q):
    return bool(re.search(
        r"^(?:那就|我想|我只想|请|帮我|改成|改为)?(?:只看|只算|只要|只研究|只标|排除|忽略|不算|不包括|"
        r"也算|加上|去掉|保留|换成|改成|改为|还要|还想|只关心|不要算|不要把|把.{1,20}(?:也|去|改|分)|引语|转述|引用|不考虑|"
        r"include|exclude|ignore|only|instead|also|change|keep|skip)", q, re.I))


def recommended(q):
    return bool(re.fullmatch(
        r"(?:你定|你决定|你来定|你看着办|都行|没想好|我?不知道|按你(?:的)?(?:建议|推荐|方案|说的)(?:的)?(?:来|做)?|"
        r"用推荐方案|就这样|直接做|就按这个来|you decide|use (?:your |the )?recommendation)[。！.! ]*", q, re.I))


def combined(brief):
    answers = [a["answer"] for a in brief.get("decisions", [])]
    if not answers:
        return brief["goal"]
    return brief["goal"][:700] + "\n" + "\n".join(answers)[-490:]


def prompt_for(brief, lang):
    """Fallback when the planner is offline or has no usable coding method."""
    q = combined(brief)
    en = lang == "en"
    if re.search(r"论文|文献|理论|编码表|theory|paper|codebook", q, re.I):
        return dict(question="Which paper or passage should guide the analysis?" if en else
                    "你希望我依据哪篇论文来判断？可以告诉我论文名，或把相关段落贴在这里。",
                    why="I’ll extract the criteria from that source." if en else "我会从原文里提取判断方法。", choices=[])
    if re.search(r"立场|态度|态度倾向|支持|stance|attitude|opposition", q, re.I):
        return dict(question="If the article quotes someone else, should their opinion count?" if en else
                    "比如文章里写「专家反对这项政策」，专家的态度也要算吗？",
                    why="I suggest separating the author’s voice from quotations." if en else
                    "建议先看作者本人的态度，避免把受访者的意见算在作者头上。",
                    choices=["Only the author", "Include quoted speakers separately"] if en else
                            ["只看作者本人", "引语也算，分开统计"])
    if re.search(r"语气|推测|肯定|不确定|certainty|tone", q, re.I):
        return dict(question="Do you want to find uncertainty, or compare it with confident claims?" if en else
                    "像「可能会发生」和「一定会发生」，你想只找推测，还是比较两种说法？",
                    why="Comparing both makes the difference in commitment visible." if en else
                    "建议把两种说法分开统计，方便看作者说得有多肯定。",
                    choices=["Compare both", "Only uncertain claims"] if en else ["两种都看", "只找推测"])
    return dict(question="What would you like to find in the sentences?" if en else "你最想从这些句子里看出什么？",
                why="Choose an example or tell me in your own words." if en else
                "可以选一个接近的例子，或者直接说你关心的现象。我来定判断方法。",
                choices=["The author’s stance", "How certain a claim is", "Who provided the information"] if en else
                        ["作者是支持还是反对", "说得有多肯定", "信息是从哪里来的"])


def local_layers(brief, lang):
    """Offer ordinary working definitions, never a substitute for a requested source."""
    q = combined(brief)
    if re.search(r"论文|文献|理论|编码表|theory|paper|codebook", q, re.I):
        return []
    en = lang == "en"
    if re.search(r"立场|态度|支持|stance|attitude", q, re.I):
        scopes = re.findall(r"引语也算|都算|都看|分开统计|包括引语|include quoted|只看作者|只算作者|"
                            r"本人|排除引|不算引|不要引语|引语不算|只关心作者|only the author", q, re.I)
        both = scopes and re.match(r"引语也算|都算|都看|分开统计|包括引语|include quoted", scopes[-1], re.I)
        if not scopes and not brief.get("decide"):
            return []
        names = (["Author","Quoted speaker"] if en else ["作者","被引述者"])[:2 if both else 1]
        return [Layer(name=name+(" stance" if en else "的立场"),
                      labels=["Support","Oppose","Reserve judgment"] if en else ["支持","反对","保留意见"],
                      guide=("Mark only explicit evaluations by the "+name.lower()+". Exclude neutral reporting." if en
                             else f"标出{name}明确表示赞同、反对或保留意见的词语。客观描述不计。"),
                      include=("I support this proposal." if en else "「我赞成这项安排」标出「赞成」。")
                              if name in ("作者","Author") else ("The expert opposed the plan." if en else
                                                            "「专家反对这一方案」标出「反对」。"),
                      exclude="The proposal was published." if en else "「方案昨天公布」没有表示立场。") for name in names]
    if re.search(r"语气|推测|肯定|不确定|certain|tone", q, re.I):
        guesses = re.search(r"只找推测|只看推测|only uncertain", q, re.I)
        return [Layer(name="Certainty" if en else "说话人有多肯定",
                      labels=(["Uncertain","Confident"] if en else ["推测","确信"])[:1 if guesses else 2],
                      guide="Use explicit assessments of likelihood. Exclude permission and ability." if en else
                      "标出表达把握程度的原词，排除许可、能力或义务的用法。",
                      include="It may rain." if en else "「可能下雨」中的「可能」表示推测。",
                      exclude="You may leave." if en else "「你可以离开」中的「可以」表示许可。")]
    if re.search(r"信息是从哪里|来源|信息来自|provided the information|source of information", q, re.I):
        return [Layer(name="Information source" if en else "信息来源",
                      labels=["Firsthand","Reported","Inferred"] if en else ["亲历","转述","推断"],
                      guide="Identify the wording that signals how the speaker knows. Skip unmarked facts." if en else
                      "标出说话人亲自观察、引用他人或依据线索推断的表达，没有来源线索时留空。",
                      include="The report says…" if en else "「据报道」提示转述。",
                      exclude="It rained." if en else "「昨天下雨了」没有明示来源。")]
    return []
