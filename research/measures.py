"""Offline examples of the same tested programs that a connected planner can produce."""
import re
import json

from .assistant import Metric
from core.programs import Program


def local_measure(question, language):
    en = language == "en"
    if re.search(r"离散度|分散度|分布均匀|分布是否均匀|\bdp\b|\bdispersion\b", question, re.I):
        node = re.search(r"""["'“‘「]([a-zA-Z][a-zA-Z'’-]{0,70})["'”’」]""", question)
        if not node:
            node = re.search(r"([a-zA-Z][a-zA-Z'’-]{0,70})\s*(?:的|在各篇中的)?(?:离散度|分散度|分布)", question)
        if not node:
            return None
        target = node[1].casefold()
        other = "other" if target != "other" else "example"
        body = "const key="+json.dumps(target)+";" + """
if(sizes.length<2 || !words.length) return null;
let offset=0,total=0;
const counts=sizes.map(n=>{
  let count=0;
  for(let i=0;i<n;i++) if(words[offset++].toLowerCase()===key) count++;
  total+=count;return count;
});
return total ? counts.reduce((s,c,i)=>s+Math.abs(c/total-sizes[i]/words.length),0)/2 : null;"""
        tests = [{"words": [target,other,target,other], "sizes":[2,2], "expected":0},
                 {"words": [target,target,other,other], "sizes":[2,2], "expected":0.5},
                 {"words": [other,other], "sizes":[1,1], "expected":None}]
        return Metric(tool="metric", unit="corpus", name=f"DP · {target}",
                      description=(f"Compare the share of {target} in each file with its share of corpus tokens, ignoring case. Lower DP means more proportional use."
                                   if en else f"比较“{target}”在各篇中的分布与篇幅占比，不区分大小写。DP 越接近 0，分布越符合篇幅比例。至少需要两份材料且有命中。"),
                      program=Program(body=body, tests=tests))
    if re.search(r"平均词长|平均单词长度|(?:average|mean) word length", question, re.I):
        name = "Mean word length" if en else "平均词长"
        description = ("Mean number of characters per token, including function words." if en else
                       "逐篇计算每个词平均有多少个字符，保留功能词和词内的连字符或撇号。")
        body = "return words.length ? words.reduce((n,w)=>n+w.length,0)/words.length : null;"
        cases = [(["a", "paper"], 3), (["work", "works"], 4.5)]
    elif re.search(r"单现词比例|单现词占比|只出现一次的词占总词数|hapax.*(?:proportion|ratio)", question, re.I):
        name = "Hapaxes / tokens" if en else "单现词占总词数的比例"
        description = ("Count types seen once in a file and divide by that file’s token count." if en else
                       "逐篇统计只出现一次的词形数，除以该篇总词数。结果用 0 到 1 的小数表示。")
        body = """const counts=new Map();
for(const w of words) counts.set(w,(counts.get(w)||0)+1);
return words.length ? [...counts.values()].filter(x=>x===1).length / words.length : null;"""
        cases = [(["a","b","b","c"], 0.5), (["a","a"], 0)]
    elif re.search(r"mattr|移动平均类符形符比|滑动窗口词汇多样性", question, re.I):
        window = re.search(r"(?:窗口|window|mattr)\s*(?:为|长度|大小|of|=|是|设为|[:：])?\s*(\d+)", question, re.I)
        if not window:
            window = re.search(r"(\d+)\s*(?:个?词|words?)\s*(?:的)?(?:窗口|window)", question, re.I)
        width = int(window[1]) if window else 50
        if not 2 <= width <= 100:
            return None
        name = f"MATTR ({width})"
        description = (f"Average the type–token ratios in all complete {width}-word windows, moving one word per step."
                       if en else f"每篇以 {width} 个词为一组，每次向右移动一个词，计算各组不同词形占比的平均值。")
        body = f"const n={width};" + """
if(words.length<n) return null;
const counts=new Map();let total=0;
for(let i=0;i<words.length;i++){
  const w=words[i];counts.set(w,(counts.get(w)||0)+1);
  if(i>=n){const old=words[i-n], left=counts.get(old)-1;
    if(left)counts.set(old,left);else counts.delete(old);}
  if(i>=n-1) total+=counts.size;
}
return total/(n*(words.length-n+1));"""
        cases = [(["a"]*width, 1/width), (["b"]*(width-1)+["c"], 2/width), (["a"], None)]
    else:
        return None
    program = Program(body=body, tests=[{"words": words, "expected": expected} for words,expected in cases])
    return Metric(tool="metric", program=program, name=name, description=description)
