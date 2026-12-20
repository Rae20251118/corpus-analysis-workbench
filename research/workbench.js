export default function({parentElement, data:d, setTriggerValue}) {
  const root = parentElement.querySelector('#cp');
  if (!root || !d) return;
  const ui = root.state ||= {page:'home', draft:'', autoRun:true, queue:[], scope:'personal', seen:-1};
  const zh = d.lang==='zh', t=(a,b)=>zh?a:b;
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num=v=>Number(v).toLocaleString(zh?'zh-CN':'en-US',{maximumFractionDigits:2});
  const icons={
    home:'M3 11 12 3l9 8v10h-6v-7H9v7H3z',
    brand:'M3 19v-6h3v6zM10 19V5h3v14zM17 19V9h3v10z',
    plus:'M12 5v14M5 12h14', overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    corpus:'M3 6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10h18',
    preprocess:'M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4h4v4H8zM14 10h4v4h-4zM6 16h4v4H6z',
    analysis:'M4 4v16h17M8 15v-4m5 4V5m5 10V8',
    quality:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8.5 11.5l2.5 2.5 5-5',
    export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5', history:'M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l3 2',
    system:'M9 4 10 2h4l1 2 2 1 2-.2 2 3-1 2v4l1 2-2 3-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2-3 1-2v-4L3 8l2-3 2 .2zM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
    model:'M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10',
    knowledge:'M3 6c0-5 18-5 18 0S3 11 3 6v12c0 5 18 5 18 0V6M3 12c0 5 18 5 18 0',
    tools:'M14 4a5 5 0 0 0-5 6L3 16a3 3 0 0 0 4 4l6-6a6 6 0 0 0 7-8l-4 4-3-3 4-4z',
    lang:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18',
    send:'M12 20V4m-7 7 7-7 7 7',tick:'M5 12l5 5L20 7',close:'M6 6l12 12M18 6 6 18',
    spark:'M10 4Q9 12 2 13q7 1 8 9 1-8 8-9-7-1-8-9zM18 2v6m-3-3h6',
    next:'M9 5l7 7-7 7',back:'M15 5l-7 7 7 7',menu:'M3 6h18M3 12h18M3 18h18',
    book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
    up:'M4 16v4h16v-4M12 16V3M6 9l6-6 6 6',lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
    search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',refresh:'M3 10a9 9 0 1 1 2 8M3 4v6h6',
  };
  const ic=(k,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${k==='brand'?'currentColor':'none'}" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
  const l={
    statistics:t('统计分析','Statistics'),plot:t('图表','Charts'),
    markers:t('逐句标注','Annotation'),metric:t('自定义指标','Custom measures'),report:t('自定义汇总','Custom report'),home:t('研究工作台','Workspace'),construction:t('句型检索','Patterns'),overview:t('项目概览','Overview'),corpus:t('我的材料','Study files'),preprocess:t('数据预处理','Preprocessing'),analysis:t('分析结果','Analysis results'),quality:t('质量检查','Quality checks'), export:t('成果中心','Results'),history:t('历史任务','Task history'),
    system:t('系统','System'),model:t('模型','Models'),knowledge:t('知识库','Knowledge base'),tools:t('工具','Tools'),
    frequency:t('词频表','Word list'),kwic:t('语境索引','KWIC'),keywords:t('关键词','Keywords'),ngrams:t('连续词组','N-grams'),collocations:t('搭配分析','Collocations'),
    target:t('目标语料','Target'),reference:t('参照语料','Reference'),personal:t('个人资料','Personal library'),supplements:t('基础资料','Shared library'),
    offline:t('本地模式','Offline'),deepseek:'DeepSeek',qwen:t('阿里云百炼','Alibaba Cloud'),custom:t('自定义兼容接口','Custom endpoint'),local:t('本机模型','Local model'),
    waiting:t('等待确认','Awaiting confirmation'),complete:t('分析完成','Analysis complete'),answered:t('已找到相关资料','Sources found'),cancelled:t('已取消','Cancelled'),failed:t('任务未完成','Task failed'),
    clarify:t('请补充研究条件','More detail needed'),disabled:t('请先在工具设置中启用所需工具。','Enable the required tool in settings.'),
    needsCorpus:t('请先添加目标语料。','Add a target corpus first.'),needsReference:t('关键词比较需要参照语料。','Keyword comparison requires a reference corpus.'),
    insufficient:t('本地资料中没有足够的证据。请调整问题或添加相关文献。','Insufficient local evidence. Refine the question or add a source.'),
  };
  const cols={group:t('分组','Group'),hits:t('出现次数','Occurrences'),item:t('项目','Item'),tokens:t('总词数','Tokens'),measure:t('指标','Measure'),value:t('结果','Value'),category:t('类别','Category'),rows:t('行数','Rows'),rule:t('匹配规则','Rule'),first:t('首词','First word'),last:t('末词','Last word'),length:t('词数','Words'),between:t('中间词数','Intervening words'),relative_frequency:t('相对频率','Relative frequency'),hit:t('编号','Hit'),match:t('匹配内容','Match'),sentence:t('语境','Context'),page:t('页码','Page'),document:t('文件','File'),verdict:t('核对结果','Decision'),reason:t('判断依据','Reason'),match_start:t('起始位置','Offset'),rank:t('排名','Rank'),word:t('词项','Word'),frequency:t('频次','Frequency'),pmw:t('每百万词频次','Per million'),target:l.target,reference:l.reference,target_pmw:t('目标组 / 百万词','Target PMW'),ref_pmw:t('参照组 / 百万词','Reference PMW'),G2:'G²',match_index:t('序号','Match'),token_position:t('词位','Position'),left_context:t('左语境','Left context'),keyword:t('检索词','Node'),right_context:t('右语境','Right context'),n:t('长度','Length'),'n-gram':t('词组','N-gram'),Collocate:t('搭配词','Collocate'),FreqLR:t('共现次数','Co-occurrences'),FreqL:t('左侧','Left'),FreqR:t('右侧','Right'),CorpusFreq:t('总频次','Total frequency'),TScore:'T-score',LogDice:'logDice',MI:'MI'};
  const pages=['home','corpus','analysis','export','history'],settings=['system','model','knowledge','tools'];
  const ids=['statistics','plot','markers','report','metric','construction','frequency','kwic','keywords','ngrams','collocations'];
  const project=name=>name||t('气候新闻研究','Climate news study');
  const btn=(act,label,cls='',extra='')=>`<button type="button" class="${cls}" data-act="${act}" ${extra}>${label}</button>`;
  const save=(label=t('保存设置','Save settings'))=>`<button type="submit" class="primary">${label}</button>`;
  const badge=x=>`<span class="tag">${x}</span>`;
  const input=(id,label,v,attrs='')=>`<label class="field">${label}<input name="${id}" value="${esc(v)}" ${attrs}></label>`;
  const number=(id,label,v,min,max)=>input(id,label,v,`type="number" required min="${min}" max="${max}"`);
  const check=(id,label,v,hint='',off=false)=>`<label class="check"><span>${label}${hint?`<small>${hint}</small>`:''}</span><input type="checkbox" name="${id}" ${v?'checked':''} ${off?'disabled':''}></label>`;
  const opts=(keys,current,labels=l)=>keys.map(k=>`<option value="${k}" ${k===current?'selected':''}>${labels[k]||k}</option>`).join('');
  const empty=(s,a='')=>`<div class="empty">${s}${a}</div>`;
  const small=s=>`<p class="muted">${s}</p>`;
  const nav=keys=>keys.map(k=>btn('go:'+k,ic(k)+l[k],ui.page===k?'selected':'')).join('');
  const left=()=>`<aside><div class="brand"><i>${ic('brand',22)}</i>CorpusPilot</div>
    <div class="navscroll"><div class="eyebrow">${t('研究项目','Research projects')}</div>
    <select id="projects" aria-label="${t('当前项目','Current project')}">${d.projects.map((n,i)=>`<option value="${i}" ${i===d.active?'selected':''}>${esc(project(n))}</option>`).join('')}</select>
    ${btn('new',ic('plus',17)+t('新建项目','New project'),'new')}
    <div class="eyebrow">${t('应用','Application')}</div><nav>${nav(pages)}</nav>
    <div class="eyebrow">${t('配置','Configuration')}</div><nav>${nav(settings)}</nav></div>
    <div class="foot">${btn('language',ic('lang')+t('切换到英文','Switch to Chinese')+'<b>'+t('EN','中')+'</b>')}</div></aside>`;
  const metrics=()=>`<div class="metrics">${[
    ['corpus',t('语料文件','Corpus files'),Object.keys(d.files).reduce((n,k)=>n+(d.materials[k]?.length||1),0)],
    ['analysis',t('目标总词数','Target tokens'),d.stats.total_tokens],
    ['book',t('目标词型数','Target types'),d.stats.unique_word_types]
  ].map(([k,name,n])=>`<div><i>${ic(k,19)}</i><span>${name}<strong>${num(n)}</strong></span></div>`).join('')}</div>`;
  const tokenPattern=()=>new RegExp(d.config.hyphen_handling==='split'?String.raw`\d+(?:[.,]\d+)+|[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*`:String.raw`\d+(?:[.,]\d+)+|[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*(?:-[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*)*`,'g');
  const wordButton=(word,file='',pos=0,exact=false)=>btn('read',esc(word),'token',`data-term="${esc(word)}" data-document="${esc(file)}" data-position="${pos}" data-exact="${exact}" title="${t('在全文中查看','View in full text')}"`);
  function linked(text,file='',position=0,exact=false){
    let html='',offset=0,n=0;
    for(const m of String(text).matchAll(tokenPattern())){
      html+=esc(text.slice(offset,m.index));offset=m.index+m[0].length;
      if(!d.config.include_numbers&&/\d/.test(m[0])){html+=esc(m[0]);continue;}
      html+=wordButton(m[0],file,position?position+n:0,exact);n++;
    }
    return html+esc(text.slice(offset));
  }
  function cell(row,i){
    const v=row[i],key=d.table.columns[i],get=k=>row[d.table.columns.indexOf(k)];
    if(d.tab==='statistics'&&key==='group')return l[v]||esc(v);
    if(d.tab==='metric'&&key==='document'&&d.steps.metric?.unit==='corpus')return t('全部材料','All files');
    if(typeof v==='number')return key==='value'?v.toLocaleString(zh?'zh-CN':'en-US',{maximumSignificantDigits:8}):key==='relative_frequency'?num(v*100)+'%':num(v);
    if(['word','keyword','Collocate','first','last','left_context','right_context','n-gram','sentence','match'].includes(key)){
      let pos=get('token_position')||0;
      if(key==='left_context')pos-=String(v).trim().split(/\s+/).length;
      else if(key==='right_context')pos++;
      else if(!['keyword','match','first'].includes(key))pos=0;
      return linked(v,get('document')||'',Math.max(0,pos),['word','Collocate','n-gram'].includes(key));
    }
    return esc(v);
  }
  function chart(){
    if(!d.chart.length)return '';
    return `<section class="chart"><div class="row"><h3>${t('高频实词分布','Top content words')}</h3><small>${t('按频次排序','By frequency')}</small></div>
      ${d.chart.map(([word,f])=>`<div class="bar"><span title="${esc(word)}">${wordButton(word,"",0,true)}</span><div><i style="width:${f/d.chart[0][1]*100}%"></i></div><b>${num(f)}</b></div>`).join('')}</section>`;
  }
  const addCorpus=()=>empty(l.needsCorpus,btn('go:corpus',ic('up')+l.corpus,'primary'));
  function collocationInfo(){
    const c=d.collocation;
    const summary=c?`<p class="muted">${t('节点频次','Node frequency')} ${num(c.node)} · ${t('原始共现','Raw pairs')} ${num(c.raw)} · ${t('显示共现','Displayed pairs')} ${num(c.shown)} · ${t('搭配词型','Types')} ${num(c.types)}</p>`:'';
    return summary+`<details class="method"><summary>${t('计数与指标定义','Counting and measures')}</summary><p>${t('O 为窗口内共现次数，R 为检索词频次，C 为搭配词频次，N 为总词数。窗口可跨句。','O counts window co-occurrences, R and C are node and collocate frequencies, and N counts all tokens. Windows may cross sentence boundaries.')}</p><p>E = R × C / N<br>MI = log₂(O / E)<br>T-score = (O − E) / √O<br>logDice = 14 + log₂(2O / (R + C))</p></details>`;
  }
  function table(){
    const a=d.table;
    if(!a)return '';
    const n=Math.max(1,Math.ceil(a.total/25));
    return `<section class="table"><div class="row"><h3>${l[d.tab]} <small>${num(a.total)} ${t('条','rows')}</small></h3>
      ${!a.find&&!ui.filterOpen?btn('filterOpen',ic('search',15)+t('筛选本表','Filter table'),'link'):`<form id="find">${ic('search',15)}<input type="search" name="find" maxlength="100" value="${esc(a.find)}" aria-label="${t('筛选结果','Filter results')}" placeholder="${t('筛选本表','Filter table')}">${btn('filterClear',ic('close',13),'link',`aria-label="${t('清除筛选','Clear filter')}"`)}</form>`}</div>
      <div class="scroll"><table><thead><tr>${a.columns.map(k=>`<th>${cols[k]||esc(k)}</th>`).join('')}</tr></thead>
      <tbody>${a.rows.map(row=>`<tr>${row.map((v,i)=>`<td class="${a.columns[i]}">${cell(row,i)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      ${!a.rows.length?empty(t('没有匹配结果','No matching rows')):''}
      <div class="pager">${btn('prev',ic('back',15),'',`aria-label="${t('上一页','Previous')}" ${!a.page?'disabled':''}`)}${a.page+1} / ${n}${btn('next',ic('next',15),'',`aria-label="${t('下一页','Next')}" ${a.page+1>=n?'disabled':''}`)}</div></section>`;
  }
  function programNote(step){
    if(!step?.program)return '';
    const count=step.program.tests.length;
    const probes=step.program.tests.map(({words,expected,sizes})=>{
      let result=expected==null?t('材料不足','Insufficient data'):Array.isArray(expected)?
        (expected.map(([a,b])=>words.slice(a,b).join(' ')).join(' · ')||t('不命中','No match')):
        Number(expected.toPrecision(7)).toString();
      let offset=0;
      const sample=(sizes?.length?sizes:[words.length]).map(size=>{
        const part=words.slice(offset,offset+size);offset+=size;
        if(part.length>7&&part.slice(0,-1).every(w=>w===part[0])){
          return part[0]+' × '+(part.at(-1)===part[0]?size:size-1)+(part.at(-1)===part[0]?'':' '+part.at(-1));
        }
        return part.join(' ');
      }).join('  /  ');
      return `<div class="probe"><span>${esc(sample)}</span><strong>${esc(result)}</strong></div>`;
    }).join('');
    return `<details class="method verified"><summary>${ic('tick',15)}${t('已通过 '+count+' 组样例测试',count+' example tests passed')}</summary>
      ${small(t('样例只验证计算过程，请再抽查真实材料。导出时勾选「分析记录」可保留完整计算方法。','Examples check the calculation. Also spot-check your data. Export analysis settings to save the method.'))}
      <div class="probeList"><div class="probe"><b>${t('试算样例','Test inputs')}</b><b>${t('核对结果','Verified result')}</b></div>${probes}</div>
      <details class="implementation"><summary>${t('查看计算方法','Show calculation')}</summary><pre>${esc(step.program.body)}</pre></details></details>`;
  }
  const markerStatus={screened:t('本机初筛','Local screening'),pending:t('待标注','Pending'),suggested:t('模型已标','Model coded'),uncertain:t('有疑问','Uncertain'),confirmed:t('已确认','Confirmed')};
  function markerFields(m={}){
    const options=d.steps.markers.layers.map((x,i)=>`<optgroup label="${esc(x.name)}">${x.labels.map((label,j)=>`<option value="${i},${j}" ${x.name===m.layer&&m.label===label?'selected':''}>${esc(x.name)} · ${esc(label)}</option>`).join('')}</optgroup>`).join('');
    return `<div class="markFields">${input('term',t('原文中的词或短语','Exact text'),m.text||'','required maxlength="1500"')}
      ${number('occurrence',t('第几处','Occurrence'),m.occurrence||1,1,100000)}
      <label class="field">${t('体系与类别','Layer and label')}<select name="code">${options}</select></label>
      ${input('reason',t('判断依据（选填）','Reason (optional)'),m.reason||'','maxlength="400"')}
      ${btn('removeField',t('删除标记','Remove mark'),'link')}</div>`;
  }
  function markerView(){
    const a=d.table,m=d.markers,s=d.steps.markers,layers=s.layers,st=m.statuses;
    const available=d.enabled.includes('markers');
    const count=m.remaining, confirmed=st.confirmed||0;
    if(!layers.length)return `<section class="markIntro"><h3>${t('先和助手聊聊你的研究','Discuss your study')}</h3><p>${esc(s.description)}</p>
      ${small(t('告诉我你想从材料里看出什么。我会拟定判断方法，再帮你逐句标注。','Describe what you want to learn. I’ll design the method and annotate the sentences.'))}
      <div class="actions">${btn('focus',t('回到对话','Return to chat'),'primary')}${!d.model?btn('go:model',t('连接模型','Connect a model'),'link'):available?btn('designMethod',t('按当前需求拟定方案','Draft a plan'),'link'):''}</div></section>`;
    const controls=!available?btn('go:tools',l.disabled,'link'):!count?small(t('全部句子已处理，可直接导出。','All sentences processed. Ready to export.')):!d.model?btn('go:model',t('连接模型，全量标注','Connect a model to annotate all'),'primary'):
      btn('annotate:all',t('自动标注 '+num(count)+' 句','Annotate all '+num(count)),'primary')+btn('annotate:one',t('先试一句','Try one sentence'),'link');
    const guide=`<details class="guide"><summary>${t('查看标注依据','View criteria')} · ${layers.map(x=>esc(x.name)).join(' ＋ ')}</summary>
      ${m.basis?.length?small(t('参考依据 · ','References · ')+esc(m.basis.join(' / '))):layers.length?small(t('工作分类，尚未核对文献来源','Working categories, sources unverified')):''}
      ${layers.map(x=>`<p><b>${esc(x.name)}</b> · ${esc(x.labels.join('、'))}</p>${small(esc(x.guide))}${x.include?small(t('计入示例 · ','Include · ')+esc(x.include)):''}${x.exclude?small(t('排除示例 · ','Exclude · ')+esc(x.exclude)):''}`).join('')}
      </details>`;
    const summary=m.summary.map(x=>`<tr><td>${esc(x.layer)}</td><td>${esc(x.label)}</td><td>${markerStatus[x.status]}</td><td>${x.markers}</td><td>${x.sentences}</td></tr>`).join('');
    const stats=summary?`<details class="guide" open><summary>${t('分类统计','Breakdown')}</summary><div class="tablewrap"><table><thead><tr><th>${t('体系','Layer')}</th><th>${cols.category}</th><th>${t('状态','Status')}</th><th>${t('标记处数','Markers')}</th><th>${t('涉及句数','Sentences')}</th></tr></thead><tbody>${summary}</tbody></table></div></details>`:'';
    if(st.pending===d.counts.markers&&!m.issue)return `<section class="markIntro planReady">
      <div class="row"><h3>${t('标注方案已准备好','Annotation plan ready')}</h3>${badge(num(count)+t(' 句',' sentences'))}</div>
      <p>${esc(s.description)}</p>
      ${layers.map(x=>`<div class="planItem"><b>${esc(x.name)}</b><p>${esc(x.guide||x.labels.join(zh?'、':', '))}</p>
        ${x.include?small(esc(x.include)):''}${x.exclude?small(esc(x.exclude)):''}</div>`).join('')}
      ${guide}${small(d.model?t('我会按这个方法处理所有句子，再把结果和有疑问的地方列在这里。','I’ll analyze all sentences and show results and uncertain cases here.'):t('连接模型后，我会逐句处理材料并汇总结果。','Connect a model to annotate the sentences and summarize the results.'))}
      <div class="actions">${controls}${btn(d.job?'adjustPlan':'focus',t('在对话中调整','Refine in chat'),'link')}</div></section>`;
    const filters=Object.keys(markerStatus).filter(k=>st[k]||a.find===k).map(k=>btn('statusFilter:'+k,markerStatus[k]+' '+(st[k]||0),a.find===k?'chosen':'')).join('');
    const cards=a.rows.map(([sid,name,page,text,status])=>{
      const marks=m.marks[sid]||[],chars=Array.from(text);
      const points=[...new Set([0,chars.length,...marks.flatMap(x=>[x.start,x.end])])].sort((a,b)=>a-b);
      const highlighted=points.slice(1).map((end,i)=>{
        const start=points[i],chunk=esc(chars.slice(start,end).join(''));
        return marks.some(x=>x.start<=start&&x.end>=end)?`<mark>${chunk}</mark>`:chunk;
      }).join('');
      const details=marks.map(x=>`<div class="markLine"><b>${esc(x.text)}${x.occurrence>1?' · #'+x.occurrence:''}</b><span>${esc(x.layer)} · ${esc(x.label)}</span>${x.uncertain?badge(markerStatus.uncertain):''}${x.reason?`<small>${esc(x.reason)}</small>`:''}</div>`).join('');
      const emptyLabel=!marks.length&&status!=='pending'?small(status==='screened'?t('未命中本机规则，仍可用模型判断。','No rule match. A model can still review this sentence.'):status==='confirmed'?t('已确认无标记','Confirmed without markers'):t('本句未发现符合条件的表达。','No matching expression found.')):'';
      return `<article class="sentenceCard"><div class="row"><small>#${sid} · ${esc(name)}${page?' · p. '+page:''}</small>${badge(markerStatus[status])}</div>
        <p class="sentenceText">${highlighted}</p>${details}${emptyLabel}
        ${available&&layers.length?`<div class="actions">${status!=='confirmed'?btn('confirmSentence:'+sid,marks.length?t('确认本句','Confirm sentence'):t('确认无标记','Confirm no markers'),'compact'):''}
          ${btn('editMarks:'+sid,marks.length?t('修改标记','Edit markers'):t('添加标记','Add markers'),'link')}</div>`:''}</article>`;
    }).join('');
    return `<section class="markIntro"><div class="row"><h3>${t('逐句标注','Sentence annotation')}</h3>${badge(t('已处理 ','Processed ')+num(d.counts.markers-(st.pending||0))+' / '+num(d.counts.markers))}</div>
      ${small(st.screened?t('当前为本机规则初筛，仅识别部分常见表达。连接模型后可按上下文重新判断。','Local rules cover common cues only. Connect a model for contextual analysis.'):t('标注结果自动汇总。可直接导出，或筛选有疑问的句子复核。','Results are summarized automatically. Export now or inspect uncertain cases.'))}
      ${guide}${stats}
      ${m.issue?`<div class="rescue">${small(m.issue==='long'?t('下一批有句子过长。请先手动确认长句，其他句子仍可继续。','A sentence is too long. Review it manually, then continue.'):t('这批没有写入，前面已核对的记录都保留了。可以试标下一句、手动处理，或换模型后接着做。','This batch was not saved. Earlier decisions are intact. Try one sentence, annotate manually or switch models.'))}${btn('go:model',t('检查模型','Check model'),'link')}</div>`:''}
      <div class="actions">${controls}</div></section>
      <section class="examples markerList"><div class="row filters">${btn('statusFilter:',t('全部','All')+' '+num(d.counts.markers),!a.find?'chosen':'')}${filters}</div>
      ${cards||small(t('没有符合当前筛选的句子。','No sentences match the filter.'))}
      <div class="pager">${btn('prev',ic('back',15),'',a.page?'':'disabled')}${a.page+1} / ${Math.max(1,Math.ceil(a.total/8))}${btn('next',ic('next',15),'',(a.page+1)*8>=a.total?'disabled':'')}</div></section>`;
  }
  function editSentence(){
    const row=d.table.rows.find(r=>r[0]===ui.sid),marks=d.markers.marks[ui.sid]||[];
    return `<div class="overlay"><form id="editSentence"><h3>${t('核对第 '+ui.sid+' 句','Review sentence '+ui.sid)}</h3><p>${esc(row[3])}</p>
      ${small(t('重复出现时填写第几处。同一处可按不同体系分别添加。','Choose the occurrence for repeated text. Add a separate entry for each layer.'))}
      ${marks.length?marks.map(markerFields).join(''):markerFields()}<div class="actions">${btn('addMark',t('再加一个','Add another'))}${btn('dismiss',t('取消','Cancel'))}${save(t('保存并确认','Save and confirm'))}</div></form></div>`;
  }
  function statView(){
    const a=d.statSummary,s=d.steps.statistics;
    const pair=s.measure==='compare';
    const fields=pair?[['difference',t('每百万词差值','Difference per million')],['G2','G²'],['p_value',t('近似 p 值','Approx. p')]]:
      [['documents',t('文件数','Files')],['mean',t('均值','Mean')],['median',t('中位数','Median')],['sd',t('样本标准差','Sample SD')],['minimum',t('最小值','Min')],['maximum',t('最大值','Max')]];
    const note=pair?t('差值为目标组减参照组。G² 按词次计算，同一篇内的重复使用可能影响判断，不代表作者间差异。','Target minus reference. G² treats tokens as independent. Within-file repetition can affect the result.')+
      (a.p_value==null?t(' 有期望频数小于 5，未给出近似 p 值。',' Expected counts below 5. Approximate p omitted.'):''):
      t('每份文件权重相同。按基础词项计算，保留停用词。少于两份文件不计算样本标准差。','Each file has equal weight. Includes stop words. Sample SD needs two files.')+
      (s.measure==='ttr'?t(' 不同篇幅会影响 TTR。',' TTR is sensitive to length.'):'')+(a.excluded?t(' 已排除无英文词项的文件 '+a.excluded+' 份。',' Excluded '+a.excluded+' files with no tokens.'):'');
    return `<section class="statPanel"><h3>${esc(s.description)}</h3><div class="statGrid">${fields.map(([k,name])=>`<div><small>${name}</small><b>${a[k]==null?'—':k==='p_value'&&a[k]<0.0001?'&lt; 0.0001':esc(Number(a[k].toPrecision(6)))}</b></div>`).join('')}</div>${small(note)}${btn('makePlot',t('用这组结果画图','Chart these results'),'link')}</section>`+table();
  }
  function figureView(){
    const a=d.figure,s=d.steps.plot,points=a.points;
    if(!points.length)return empty(t('目前没有可绘制的数值。','No numeric results to plot.'));
    const title=(s.source==='statistics'?d.steps.statistics?.description:s.source==='metric'?d.steps.metric?.name:l[s.source])||l[s.source];
    const unit=({markers:t('标记处数','Markers'),candidates:t('候选处数','Candidates'),value:t('数值','Value')})[a.unit]||cols[a.unit]||a.unit;
    const vals=points.map(p=>p[1]),lo=Math.min(0,...vals),hi=Math.max(0,...vals),x=v=>240+385*(v-lo)/(hi-lo||1);
    const h=92+points.length*36;
    const rows=points.map(([label,value],i)=>{
      const y=i*36+78,name=s.source==='statistics'&&d.steps.statistics?.measure==='compare'?l[label]:label;
      const color=value<0?'#b85531':'#2368bc';
      return `<g><title>${esc(name)} · ${esc(value)}</title><text x="224" y="${y+5}" text-anchor="end">${esc(name.length>24?name.slice(0,23)+'…':name)}</text>
        ${s.kind==='dot'?`<path d="M${x(0)} ${y}H${x(value)}" stroke="#b7cde8" stroke-width="2"/><circle cx="${x(value)}" cy="${y}" r="6" fill="${color}"/>`:
        `<rect x="${Math.min(x(0),x(value))}" y="${y-9}" width="${Math.abs(x(value)-x(0))}" height="18" rx="4" fill="${color}"/>`}
        <text x="742" y="${y+5}" text-anchor="end">${esc(Number(value.toPrecision(6)))}</text></g>`;
    }).join('');
    return `<section class="figPanel"><div class="row"><h3>${t('结果图','Figure')}</h3>${btn('savePlot',t('下载 SVG 图','Download SVG'),'compact')}</div>
      <svg id="studyPlot" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 ${h}" role="img" aria-label="${esc(title)}" font-family="Arial, Microsoft YaHei, sans-serif" font-size="14" fill="#263f5e"><rect width="760" height="${h}" fill="white"/>
      <text x="16" y="32" font-size="18" font-weight="bold">${esc(title.slice(0,29))}</text><text x="742" y="32" text-anchor="end">${esc(unit)}</text>
      <path d="M16 50H744 M${x(0)} 58V${h-28}" stroke="#dae4ef"/>${rows}</svg>
      ${small(t('按结果表顺序展示 '+points.length+' 项。可在对话中调整数量或换成点图、条形图。','Showing '+points.length+' items. Ask to change the number of items or switch between bars and dots.'))}</section>`+table();
  }
  function analysis(){
    const k=d.tab,s=d.steps[k]||{},w=d.settings.window;
    const current=d.runs.find(r=>r.id===d.selectedRun);
    const visible=[...new Set([...(current?.tools||['frequency']),k])];
    const switches=d.runs.map((r,i)=>`<option value="${r.id}" ${r.id===d.selectedRun?'selected':''}>${d.runs.length-i} · ${r.time} · ${esc(r.title||l[r.tab])}</option>`).join('');
    const tabs=`<div class="runPicker"><label>${t('研究任务','Research tasks')} · ${d.runs.length}<select id="runPicker" ${d.runs.length?'':'disabled'}>${switches||`<option>${t('材料概览','File overview')}</option>`}</select></label>${btn('focus',t('＋ 新分析','＋ New analysis'),'primary')}</div>
      <nav class="tabs">${visible.map(id=>btn('tab:'+id,l[id],id===k?'selected':'')).join('')}
      <select id="moreResults" aria-label="${t('其他分析','Other analyses')}"><option value="">${t('更多分析','More analyses')}</option>${ids.filter(id=>!visible.includes(id)&&(id in d.counts||!['markers','report','metric','construction','plot','statistics'].includes(id))).map(id=>`<option value="${id}">${l[id]}</option>`).join('')}</select></nav>`;
    if(k==='plot'&&d.figure)return tabs+figureView();
    if(k==='statistics'&&d.statSummary)return tabs+statView();
    if(k==='markers'&&d.markers)return tabs+markerView();
    if(!d.valid)return tabs+(d.overview.sentences?empty(t('当前材料可以逐句标注。词频等工具需要英文词项。','These files support sentence annotation. Word tools need English tokens.'),btn('focus',t('提出标注需求','Describe the annotation task'),'primary')):addCorpus());
    if(k==='metric')return tabs+`<section class="resultintro"><h3>${esc(s.name||l.metric)}</h3><p>${esc(s.description)}</p>
      ${d.table?.rows.some(row=>row.at(-1)==='—')?small(t('横线表示材料不足以计算此项，不计作零。','A dash marks insufficient data. It does not count as zero.')):''}
      ${programNote(s)}</section>`+table();
    if(k==='report')return tabs+`<section class="resultintro"><h3>${l.report}</h3><p>${esc(s.description)}</p>
      ${s.source?btn('tab:'+s.source,t('查看原始结果','View source')+' · '+l[s.source]+ic('next',14),'link'):''}
      ${s.source==='construction'?small(t('按候选用例汇总，核对后可要求仅统计已计入的例句。','Based on candidates. Ask for included examples only after review.')):''}</section>`+table();
    if(k==='construction')return tabs+examples();
    if(k==='frequency')return tabs+metrics()+chart()+table()+btn('go:quality',l.quality)+' '+btn('go:overview',l.overview);
    if(!d.enabled.includes(k))return tabs+empty(l.disabled,btn('go:tools',l.tools));
    if(k==='keywords'&&!d.refSize)return tabs+empty(l.needsReference,btn('go:corpus',l.corpus));
    const query=input('query',cols.keyword,s.query||d.chart[0]?.[0]||'','required maxlength="100"');
    const min=number('minimum',t('最低频次','Minimum frequency'),s.minimum??1,1,1000000);
    const fields={
      kwic:query+number('window',t('单侧窗口','Window per side'),s.window??w,0,50),
      keywords:min,
      ngrams:number('n',t('词组长度','N-gram length'),s.n??2,1,3),
      collocations:query+number('left',t('左窗口','Left window'),s.left??Math.min(w,10),0,10)+number('right',t('右窗口','Right window'),s.right??Math.min(w,10),0,10)+min+`<label class="field">${t('排序依据','Sort by')}<select name="sort">${opts(['LogDice','MI','TScore','FreqLR','FreqL','FreqR'],s.sort,cols)}</select></label>`
    };
    return tabs+`<section><h3>${l[k]}</h3>${small(descriptions[k])}<form class="inline" id="run">${fields[k]}${save(t('运行分析','Run analysis'))}</form>${k==='collocations'?collocationInfo():''}</section>`+table();
  }
  const descriptions={
    statistics:t('按篇汇总或比较两组材料中的用词。','Summarize files or compare a word across two corpora.'),
    plot:t('根据已有结果生成可下载的图。','Draw downloadable figures from results.'),
    markers:t('逐句标记原文，按一套或多套标准分类。','Mark original spans and classify them in one or more layers.'),
    metric:t('按研究需要编写并试跑计算方法，按文件或全库计算指标，也能查找复杂形式。','Test custom methods for document measures and more complex searches.'),
    report:t('对已有结果继续筛选、分组和排序。','Filter, group and rank existing results.'),
    construction:t('根据描述找出特定的句型，列出原句并按文件统计。','Find constructions, list examples and count by file.'),
    frequency:t('计算词频与每百万词频次。词频概览始终可见。','Count tokens and normalized frequencies. The overview stays available.'),
    kwic:t('按完整单词检索并展示左右语境，窗口以词为单位。','Find an exact token and display context on both sides.'),
    keywords:t('按对数似然比 G² 排序，仅展示在目标语料中相对更常见的词。','Rank words overrepresented in the target by log-likelihood ratio G².'),
    ngrams:t('统计连续 1 至 3 词的组合，保留原始词位。','Count contiguous sequences of one to three tokens.'),
    collocations:t('统计左右窗口内的共现，支持互信息、T 值与 logDice。','Measure nearby co-occurrences with MI, T-score and logDice.')
  };
  const presets={offline:['',''],deepseek:['https://api.deepseek.com','deepseek-flash'],qwen:['https://dashscope.aliyuncs.com/compatible-mode/v1','qwen-plus'],custom:['',''],local:['http://127.0.0.1:11434/v1','']};
  function model(){
    const k=ui.provider??d.provider,[url,id]=presets[k],manual=['custom','local'].includes(k);
    return `<section><div class="row"><h3>${t('当前连接','Current connection')}</h3>${badge(esc(d.model||l.offline))}</div>
      ${small(t('使用自己的服务商账号和密钥。密钥仅在当前会话有效，费用由服务商按你的账户结算。','Use your own account and key. Keys last for this session only. Your provider bills your account.'))}
      ${d.provider!=='offline'?btn('forget',t('清除密钥并断开','Clear key and disconnect'),'danger'):''}</section>
    <form id="connect"><section><h3>${t('模型配置','Model settings')}</h3>
      <label class="field">${t('服务商','Provider')}<select name="provider" id="provider">${opts(Object.keys(presets),k)}</select></label>
      ${k==='offline'?small(t('本地检索、手动分析和常用分析指令无需密钥。生成研究建议需连接模型。','Search, direct analysis and common commands run without a key. Connect a model for generated advice.')):
        input('base',t('接口地址','Base URL'),k===d.provider&&manual?d.endpoint:url,`type="url" required ${manual?'':'readonly'} placeholder="https://…/v1"`)+
        input('model',t('模型名称','Model ID'),k===d.provider?d.model:id,'required maxlength="150" autocomplete="off"')+
        input('secret',t('接口密钥','API key')+(k==='local'?t('（可选）',' (optional)'):''),'',`type="password" autocomplete="new-password" ${k==='local'?'':'required'}`)+
        `<details class="method"><summary>${t('兼容性选项','Compatibility options')}</summary>${check('json',t('请求 JSON 格式','Request JSON mode'),k===d.provider?d.jsonMode:true)}</details>`+
        small(t('提问时可发送本项目近期对话、方案、结果表名和行数，以及相关的内置资料片段。不会自动发送语料原文。请核对接口地址，测试可能产生少量费用。','Questions may include recent project chat, plans, table names and row counts, and relevant built-in excerpts. Source files stay local. Verify the URL. A test may incur a small charge.'))}
      <div class="actions">${save(t('应用配置','Apply'))}${k==='offline'?'':`<button type="submit" value="test">${t('测试并应用','Test and apply')}</button>`}</div></section></form>`;
  }
  function system(){
    return `<form id="system"><section><div class="row"><h3>${t('研究助手','Research assistant')}</h3>${badge(t('语言学与语料库研究','Linguistics and corpus research'))}</div>
      ${small(t('研究助手可以直接运行本机分析。关闭自动运行后，你可以先看方案。','Switch off automatic analysis to review each plan first.'))}
      ${check('share',t('允许模型参考我上传的论文','Let the model consult my references'),d.settings.share,t('开启后会将相关摘录和文件名发给所选模型。研究材料仍保留在本机。','Shares relevant excerpts and filenames with your model. Study files stay local.'))}
      <div class="actions">${save()}</div></section></form>
      <section><h3>${t('显示语言','Display language')}</h3><div class="actions">${btn('language',ic('lang')+t('切换到英文','Switch to Chinese'))}</div></section>`;
  }
  const formats='.pdf,.doc,.docx,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp,.txt,.md';
  const upload=(name,accept=formats,multiple=true,title=t('选择文件','Choose files'))=>`<label class="upload">${ic('up',18)}${title}<input type="file" data-file="${name}" accept="${accept}" ${multiple?'multiple':''}></label>`;
  function knowledge(){
    const scope=ui.scope,docs=d.docs.filter(v=>v.scope===scope);
    return `<p class="lead">${t('把希望助手参考的论文、教材或研究笔记放在这里。','Add papers, books or research notes for the assistant to consult.')}</p>
      <nav class="tabs">${['personal','supplements'].map(x=>btn('scope:'+x,l[x],x===scope?'selected':'')).join('')}</nav>
      <section><h3>${scope==='personal'?t('我的参考资料','My references'):t('补充基础资料','Additional background reading')}</h3>
      ${small(t('文档保存在本机，所有项目都能使用。','Saved on this computer for all projects.'))}
      <div class="drop" data-drop="docs">${upload('docs')}<small>${t('可一次选择多份文件，每份最多 20 MB','Select multiple files, up to 20 MB each')}</small></div>
      ${small(d.settings.share?t('已允许模型阅读相关摘录。','Relevant excerpts can be shared with the model.'):t('仅在本机查阅。可在系统中允许模型阅读相关摘录。','Local only. You can allow your model to read excerpts in System.'))}
      ${docs.map(v=>`<div class="item"><b>${esc(v.name)}</b>${btn('delete:'+v.id,t('删除','Delete'),'danger')}</div>`).join('')}</section>`;
  }
  function fileRows(slot,full=false){
    const f=d.files[slot];
    if(!f)return '';
    const items=d.materials[slot]||[];
    if(!items.length)return `<div class="item"><span>${ic('book')} ${esc(f.name)}</span>${badge(t('示例','Demo'))}</div>`;
    return '<div class="materialList">'+items.map(m=>{
      const tags=[m.scanned?t('已识别图片文字，请核对','Text recognized. Check transcription.'):'',m.blank?m.blank+t(' 页未识别到文字',' pages with no text'):'', m.cleaned?t('已整理','Prepared'):t('使用原文','Original')].filter(Boolean);
      const changes={margins:t('去掉重复页眉、页脚或页码','Removed page furniture'),hyphens:t('合并行尾断词','Rejoined split words'),wraps:t('连接断行','Joined wrapped lines'),artifacts:t('去掉隐藏字符','Removed control characters'),spacing:t('整理空白','Normalized spacing')};
      return `<div class="material"><div class="row"><div><b>${esc(m.name)}</b><small>${tags.join(' · ')}</small></div>
        ${btn('remove:'+slot,t('移除','Remove'),'danger',`data-id="${m.id}"`)}</div>
        <details ${full&&items.length===1?'open':''}><summary>${t('检查整理结果','Check prepared text')}</summary>
        ${small(Object.keys(m.changes).map(k=>changes[k]).join(' · ')||t('原文可直接使用。','No changes needed.'))}
        <div class="compare"><div><b>${t('识别原文','Extracted text')}</b><pre>${esc(m.before)}</pre></div><div><b>${t('整理后','Prepared text')}</b><pre>${esc(m.after)}</pre></div></div>
        ${btn('clean:'+slot,m.cleaned?t('改用原文','Use original'):t('使用整理后的文字','Use cleaned text'),'',`data-id="${m.id}"`)}</details></div>`;
    }).join('')+`</div><div class="row materialTotal"><span>${t('已添加 '+items.length+' 份材料',items.length+' files added')}</span>
      ${btn('removeGroup:'+slot,t('全部移除','Remove all'),'link danger')}</div>`;
  }
  function corpus(){
    const total=Object.values(d.materials).reduce((n,items)=>n+items.length,0);
    return `<p class="lead">${t('上传研究材料。我会识别文字、处理断行，并保留原文供你核对。中英文都能逐句标注，词频等统计按英文词项计算。','Add study files. I’ll extract text and repair line breaks. Sentence annotation supports Chinese and English. Word statistics use English tokens.')}</p>`+
      ['target','reference'].map(k=>`<section data-drop="${k}"><div class="row"><h3>${k==='target'?t('研究材料','Study files'):t('对比材料（可选）','Comparison files (optional)')}</h3>${upload(k)}</div>
        ${small(k==='target'?t('可以添加多份文件，统计时会区分每份材料。','Add several files. Matches remain tied to each source.'):t('只在需要比较两组用词时添加。','Only needed to compare word use between groups.'))}
        ${d.sample?small(t('添加自己的材料后，示例会自动移除。','Adding your files removes both demo files.')):''}${fileRows(k,true)}</section>`).join('')+
        (total?`<div class="row allFiles"><b>${t('共上传 '+total+' 份材料',total+' files uploaded')}</b>${d.materials.target?.length&&d.materials.reference?.length?btn('removeGroup:all',t('移除所有材料','Clear both groups'),'danger'):''}</div>`:'')+
        btn('focus',t('提出研究问题','Ask a research question')+ic('next'),'primary')+' '+btn('go:preprocess',t('更多处理选项','More options'),'link');
  }
  function home(){
    const real=!d.sample&&d.overview.sentences>0;
    return `<div class="welcome"><h2>${t('你想从材料里发现什么？','What would you like to find out?')}</h2>
      <p>${t('上传材料，在研究助手里说说你想查什么。','Add materials and ask in your own words. I’ll propose a plan first.')}</p></div>
      <section class="launch" data-drop="target">
        <div class="row"><h3>${t('研究材料','Your materials')}</h3>${real?upload('target',formats,true,t('继续添加','Add more')):''}</div>
        ${real?fileRows('target'):`<div class="drop hero"><i>${ic('up',24)}</i><b>${t('把文件拖到这里，或点击选择','Drop files here or choose them below')}</b>
        <small>${t('PDF、Word、图片、扫描件或文本 · 支持多选','PDF, Word, images, scans or text · Multiple files supported')}</small>${upload('target',formats,true,t('上传材料','Add files'))}</div>`}
        <div class="row hint"><small>${real?num(d.overview.sentences)+t(' 句，已准备好',' sentences ready'):d.sample?t('未上传时，可用气候新闻示例试一试。','Try the climate news demo without uploading.'):t('研究方法问题可以直接提问。','Ask about methods without a file.')}</small>${btn('go:corpus',real?t('检查材料','Inspect files'):t('管理材料','Manage files'),'link')}</div>
      </section>
      <div class="row homeActions">${btn('focus',t('向研究助手提问','Ask the assistant')+ic('next',15),'mobile primary')}
      ${(d.valid||d.markers)?btn('go:analysis',t('查看分析结果','View results')+ic('next',15),'link'):''}</div>
      ${real&&d.valid?chart():''}`;
  }
  function examples(){
    const rows=d.construction,a=d.table,step=d.steps.construction;
    if(!rows.length)return empty(t('告诉我想查的句型或举一个例子，我来拟定检索方案。','Describe the construction or give an example and I’ll propose a search.'),btn('go:home',t('提出问题','Ask a question'),'primary'));
    const r=rows[0],labels={pending:t('待核对','Unreviewed'),keep:t('计入','Included'),drop:t('排除','Excluded'),modelKeep:t('模型建议计入','Model included'),modelDrop:t('模型建议排除','Model excluded'),uncertain:t('需要判断','Needs review')};
    const preview=a.rows.filter(x=>x[6]==='pending').length;
    const metric=(v,l)=>`<div><span>${l}<strong>${v}</strong></span></div>`;
    return `<section class="resultintro"><h3>${t('检索结果','Search results')}</h3><p>${esc(step.description)}</p>
      <div class="metrics">${metric(num(r.candidates),t('候选用例','Candidates'))}${metric(num(r.included),t('已计入','Included'))}${metric(num(r.pending),t('待核对','Unreviewed'))}</div>
      <p>${t('在 '+(rows.length-1)+' 份材料的 '+num(r.tokens)+' 个词中，找到 '+num(r.candidates)+' 处符合检索形式的用例。','Found '+num(r.candidates)+' matching spans in '+num(r.tokens)+' words across '+(rows.length-1)+' file(s). ')}
      ${r.pending?t('还有 '+r.pending+' 处需要核对。','There are '+r.pending+' left to review.'):t('核对后计入 '+r.included+' 处，排除 '+r.excluded+' 处。','Included '+r.included+' after review and excluded '+r.excluded+'.')}</p>
      ${d.categories.length?`<div class="categoryList">${d.categories.map(c=>`<span>${esc(c.name)} <b>${num(c.count)}</b></span>`).join('')}</div>${small(t('只统计已归类的例句，待核对的还未计入。','Only classified examples are counted. Pending examples are excluded.'))}`:''}
      ${step.pattern==='SENTENCE'?small(t('已逐句列出材料，请结合判断标准核对。','Every sentence is listed for review.')):`<div class="expand">${small(t('自动检索可能漏掉用例。','Automatic searches can miss examples.'))}${btn('expand',t('改为逐句检查','Check every sentence'),'link')}</div>`}
      <details><summary>${t('按文件查看次数和频率','Counts and rates by file')}</summary><div class="scroll"><table>
      <thead><tr>${[t('文件','File'),t('总词数','Words'),t('候选','Found'),t('计入','Included'),t('待核对','Pending'),t('候选 / 百万词','Candidates / million'),t('核对后 / 百万词','Reviewed / million')].map(x=>`<th>${x}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(x=>`<tr><td>${esc(x.document||t('合计','Total'))}</td><td>${num(x.tokens)}</td><td>${x.candidates}</td><td>${x.included}</td><td>${x.pending}</td><td>${x.pmw==null?'—':num(x.pmw)}</td><td>${x.reviewed_pmw==null?'—':num(x.reviewed_pmw)}</td></tr>`).join('')}</tbody>
      </table></div></details>${step.program?programNote(step):`<details><summary>${t('查看检索规则','Search rule')}</summary><code>${esc([step.pattern,...(step.alternatives||[])].join(' · '))}</code></details>`}</section>
      <section class="examples"><div class="row"><h3>${t('逐句核对','Review examples')}</h3>
      ${d.provider!=='offline'&&d.unreviewed?`<div>${preview&&preview<d.unreviewed?btn('review:page',t('仅本页','This page')):''} ${btn('review:all',ic('spark')+t('让模型核对','Review with model'),'primary')}</div>`:''}</div>
      ${d.provider==='offline'&&d.unreviewed?small(t('可以自己判断，也可以连接模型后让它协助核对。','Check these examples yourself or connect a model for help.')+' '+btn('go:model',t('连接模型','Connect model'),'link')):''}
      ${r.candidates?`<div class="actions filters">${[['',t('全部','All')],['needsReview',t('待核对','Needs review')],['uncertain',t('模型无法判断','Model unsure')]].filter(([v])=>v!=='uncertain'||a.find===v||r.pending>d.unreviewed).map(([v,name])=>btn('filter:'+v,name,a.find===v?'chosen':'')).join('')}</div>`:''}
      ${a.rows.map(([id,match,sentence,file,page,pos,status,reason,start,...extra])=>{
        const idx=Array.from(sentence).slice(0,start).join('').length;
        return `<article><small>${id} · ${esc(file)}${page?' · '+t('第 '+page+' 页','p. '+page):''} · ${t('第 '+pos+' 词','word '+pos)}</small>
          <p>${linked(sentence.slice(0,idx),file)}<mark>${linked(match,file,pos)}</mark>${linked(sentence.slice(idx+match.length),file)}</p>
          ${reason?small(esc(reason)):''}<div class="row">${badge(labels[status])}<div>${d.categories.length?`<select class="classify" aria-label="${t('选择类别','Select category')}" data-id="${id}"><option value="" disabled ${!extra.at(-1)?'selected':''}>${t('选择类别','Category')}</option>${d.categories.map(c=>`<option value="${esc(c.name)}" ${c.name===extra.at(-1)?'selected':''}>${esc(c.name)}</option>`).join('')}</select>`:''}${['keep','drop','pending'].filter(k=>k!=='keep'||!d.categories.length).map(k=>btn('mark:'+k,({keep:t('计入','Include'),drop:t('排除','Exclude'),pending:t('撤销','Reset')})[k],status===k?'chosen':'',`data-id="${id}"`)).join('')}</div></div></article>`;
      }).join('')||small(a.find?t('这组例句已核对完。','No examples left in this view.'):t('没有找到符合规则的句子，可以更换说法或给一个例句。','No candidates found. Try a different description or an example.'))}
      <div class="pager">${btn('prev',ic('back',15),'',!a.page?'disabled':'')}${a.page+1} / ${Math.max(1,Math.ceil(a.total/12))}${btn('next',ic('next',15),'',(a.page+1)*12>=a.total?'disabled':'')}</div></section>`;
  }
  function exportForm(popup){
    const resultNames={statistics:'StudyData',plot:'FigureData',markers:'Sentences',metric:'Measures',frequency:'Frequencies',kwic:'KWIC',keywords:'Keywords',ngrams:'Ngrams',collocations:'Collocations',construction:'Examples',report:'Report'};
    const selected=!d.valid&&d.markers&&d.tab!=='plot'?'Sentences':d.tab in d.counts?resultNames[d.tab]:'Frequencies';
    const outputs=Object.keys(d.counts).filter(k=>d.valid||k==='markers'||k==='plot').map(k=>[resultNames[k],k==='markers'?t('逐句原文与进度','Sentences and progress'):k==='construction'?t('例句与核对记录','Examples and decisions'):l[k],d.counts[k]]);
    if(d.statSummary)outputs.push(['StudySummary',t('统计摘要','Statistical summary')]);
    if(d.markers)outputs.push(['Markers',t('标记明细与判断依据','Markers and reasons')],['Codebook',t('标注方法与判据','Coding guide')],['AnnotationSummary',t('全部标注统计（按状态）','All annotations by status')],['MarkerCounts',t('分类统计（仅已确认）','Confirmed counts')]);
    if(d.construction.length)outputs.push(['ConstructionCounts',t('按文件统计构式频率','Pattern counts per file')]);
    const extras=[['Statistics',t('语料概览','Corpus overview')],['Preprocessing',t('文字处理设置','Text settings')],['ResearchSettings',t('分析记录','Analysis settings')]];
    if(d.collocation)extras.push(['CollocationSettings',t('搭配分析设置','Collocation settings')]);
    if(Object.keys(d.materials).length)extras.push(['Materials',t('材料清单','File list')]);
    const choice=([key,name,count])=>`<label class="sheet"><input type="checkbox" name="sheet" value="${key}" ${(key===selected||selected==='StudyData'&&key==='StudySummary'||selected==='Sentences'&&['Markers','AnnotationSummary'].includes(key))?'checked':''}><span>${name}</span>${count!=null?small(num(count)+t(' 行',' rows')):''}</label>`;
    return `<form id="sheets"><div class="row"><h3>${t('选择导出内容','Choose sheets')}</h3>${popup?btn('dismiss',ic('close'),'',`aria-label="${t('关闭','Close')}"`):''}</div>
      <div class="row pick">${small(t('每项单独一张表，包含全部结果行。','One sheet per selection, including all rows.'))}${btn('selectSheets',t('全选','All'),'link')}</div>
      <div class="choices">${outputs.map(choice).join('')}<div class="eyebrow">${t('附加信息','Details')}</div>${extras.map(choice).join('')}</div>
      <div class="actions">${save(ic('export',16)+t('导出 Excel','Export Excel'))}${d.valid?btn('onlyFrequency',t('只选词频表','Word list only'),'link'):''}</div></form>`;
  }
  function reader(){
    const src=d.source, letters=Array.from(src.text);
    let from=0,html='';
    src.ranges.forEach(([start,end],i)=>{
      html+=esc(letters.slice(from,start).join(''))+`<mark data-hit="${i}">${esc(letters.slice(start,end).join(''))}</mark>`;from=end;
    });
    html+=esc(letters.slice(from).join(''));
    return `<div class="overlay"><div class="reader" role="dialog" aria-modal="true" aria-label="${t('材料全文','Full text')}">
      <div class="row"><h3>${t('材料全文','Full text')} · ${esc(src.term)}</h3>${btn('dismiss',ic('close'),'',`aria-label="${t('关闭','Close')}"`)}</div>
      <div class="row readerTools"><select id="docSelect" aria-label="${t('所在材料','Source file')}">${src.documents.map(doc=>`<option value="${esc(doc.name)}" ${doc.name===src.name?'selected':''}>${esc(doc.name)} · ${num(doc.count)}</option>`).join('')}</select>
      <div class="actions">${btn('hit:prev',ic('back',16),'',`aria-label="${t('上一处','Previous occurrence')}"`)}<span id="hitCount"></span>${btn('hit:next',ic('next',16),'',`aria-label="${t('下一处','Next occurrence')}"`)}</div></div>
      <div class="fullText" tabindex="0">${html}</div></div></div>`;
  }
  function focusHit(n){
    const total=d.source.ranges.length;
    ui.hit=(n+total)%total;
    root.querySelector('#hitCount').textContent=(ui.hit+1)+' / '+total;
    root.querySelector('.reader mark.current')?.classList.remove('current');
    const selected=root.querySelector(`.reader [data-hit="${ui.hit}"]`);
    selected.classList.add('current');
    selected.scrollIntoView({block:'center'});
  }
  function center(){
    const p=d.config;
    switch(ui.page) {
      case 'home':return home();
      case 'analysis':return analysis();
      case 'system':return system();
      case 'model':return model();
      case 'knowledge':return knowledge();
      case 'corpus':return corpus();
      case 'tools':return `<form id="tools"><section><div class="row"><h3>${t('分析工具','Analysis tools')}</h3></div>${small(t('选择助手可以使用的分析方法。','Select local tools available for assisted and direct analysis.'))}${ids.map(k=>check(k,l[k],d.enabled.includes(k),descriptions[k])).join('')}${save()}</section></form>`;
      case 'preprocess':return `<form id="preprocess"><section><h3>${t('英文分词与过滤','English tokenization and filtering')}</h3>
        ${check('lowercase',t('统一为小写','Lowercase tokens'),p.lowercase)}
        ${check('include_numbers',t('保留数字','Include numbers'),p.include_numbers)}
        ${check('preserve',t('保留连字符词','Preserve hyphenated words'),p.hyphen_handling==='preserve')}
        ${check('stopwords_enabled',t('过滤英文停用词','Filter English stopwords'),p.stopwords_enabled,t('在划定窗口后过滤。总词数和原始词位不受此选项影响。','Filter after constructing windows. Token totals and positions stay unchanged.'))}
        <details class="method"><summary>${t('分词规则与停用词','Tokenization and stopwords')}</summary>${small(t('标点分隔词项，单词内部的撇号保留。数字过滤会移除含数字的词项。语境窗口可跨越标点和换行。','Punctuation separates tokens. Internal apostrophes remain. Number filtering drops tokens containing digits. Contexts may cross punctuation and newlines.'))}<p>${esc(d.stopwords.join(', '))}</p></details>
        ${small(t('保存后将重算词频，清除之前的分析结果和待确认计划。','Saving recalculates frequencies and clears previous results and pending plans.'))}${save(t('应用并重新计算','Apply and recalculate'))}</section></form>`;
      case 'history':return `<section><h3>${l.history}</h3>${d.history.map(h=>`<div class="item"><div>${esc(h.question||h.tools.map(k=>l[k]).join(' · '))}<small>${h.time} · ${l[h.status]}</small></div></div>`).join('')||small(t('当前项目还没有已结束的任务。','No finished tasks yet.'))}</section>`;
      case 'quality':return !d.valid?addCorpus():`<section><h3>${t('语料与结果核查','Corpus and result validation')}</h3>${[
        [t('目标语料分词','Target tokenization'),num(d.stats.total_tokens)],
        [t('词频合计与过滤后词数一致','Frequency total matches filtered tokens'),ic('tick')],
        [t('可用于关键词比较的参照词数','Reference tokens for comparison'),num(d.refSize)],
        [t('通过任务核查的工具','Validated tools'),Object.keys(d.steps).map(k=>l[k]).join(' · ')||'—']
      ].map(([a,b])=>`<div class="item">${a}<b>${b}</b></div>`).join('')}${small(t('自动检查覆盖计数和结果结构。研究样本的可比性仍需人工判断。','Automatic checks cover counts and result structure. Review sample comparability separately.'))}</section>`;
      case 'export':return !d.valid&&!d.markers?addCorpus():exportForm(false);
      default:return metrics()+`<section><h3>${esc(project(d.projects[d.active]))}</h3>${small(t('项目语料和历史保留在当前会话中，请及时导出成果。','Corpora and history last for this session. Export results before leaving.'))}<div class="item">${t('类符形符比','Type-token ratio')}<b>${num(d.stats.type_token_ratio*100)}%</b></div>${['target','reference'].map(k=>`<div class="item">${l[k]}<b>${esc(d.files[k]?.name||'—')}</b></div>`).join('')}<div class="actions">${btn('go:corpus',l.corpus)}${btn('go:analysis',l.analysis,'primary')}</div></section>`+chart();
    }
  }
  const prompts=[
    t('帮我做统计分析。','Help me run statistical analysis.'),
    t('画一张前十个高频词的条形图。','Plot the top 10 words as a bar chart.'),
    t('用我的材料复现论文中的研究方法。','Replicate a paper’s method on my corpus.'),
    t('逐篇计算平均词长，用表格对比。','Calculate mean word length for each document.'),
    t('统计词频，只保留出现至少 3 次的前 20 个词。','List the top 20 words occurring at least 3 times.'),
    t('统计 there be 句型出现了几次，列出原句。','How often does the there be construction occur? List the sentences.'),
    t('找出“climate”出现的所有句子，分文件统计。','Find every occurrence of “climate” and count by file.'),
    t('比较两组材料，哪些词在第一组更常见？','Compare the groups and extract keywords.'),
    t('我想比较两组新闻，怎样选材料才公平？','How can I choose comparable news samples?')
  ];
  const titles={
    corpus:'What is corpus linguistics?',wordlist:'Frequency lists and keywords',normalize:'Comparing corpora of unequal sizes',
    ll:'Log likelihood and effect size',kwic:'Choosing a KWIC window',collocation:'Collocation windows and counting units',
    association:'Choosing MI, T-score or logDice',logdice:'Interpreting logDice',ttr:'Types, tokens and TTR',
    ngram:'N-grams, stopwords and adjacency',preprocessing:'Tokenization, case and hyphens',antconc:'Checking results in AntConc',
    design:'Reproducible research design',sampling:'Comparable news samples',reference:'Choosing a reference corpus',
    precision:'Estimating precision and recall',annotation:'Annotation and agreement',statistics:'Units of observation and statistical tests',
    methods:'What to report in a methods section',phonology:'Phonetics, phonology and allophones',morphology:'Morphemes and productivity',
    syntax:'Constituents and word sequences',semantics:'Semantics, pragmatics and implicature',diachronic:'Diachronic research with COHA',
    coca:'Comparisons with COCA',bnc:'Written and spoken proportions in the BNC',ccl:'Historical and modern Chinese in CCL',
    wals:'Structural comparison using WALS','collocation-paper':'Evaluating types of collocation','wordorder-paper':'Coding word order',
    'anaphora-paper':'Studying the low-frequency expression “do thus”',linguistics:'Questions in linguistics',bnc2014:'Using Spoken BNC2014',
    bcc:'Selecting BCC channels',clec:'Error analysis with CLEC',icle:'First-language effects in ICLE',
    ud:'Using Universal Dependencies',glottolog:'Finding grammars and dictionaries'
  };
  function source(e,i){
    const loc=zh?e.locator:e.locator.replace(/PDF 第 (\d+) 页/g,'PDF p. $1');
    const original=/^https:\/\/[^\s]+$/i.test(e.pdf||'')?e.pdf:e.url;
    const href=/^https:\/\/[^\s]+$/i.test(original)?`<a href="${esc(original)}" target="_blank" rel="noopener noreferrer">${t('查看原文','Original source')} ↗</a>`:'';
    const title=zh?e.title:e.english_title||titles[e.id]||e.title;
    return `<details><summary>[${i+1}] ${esc(title)}</summary><small>${esc([e.by,loc,e.license].filter(Boolean).join(' · '))}</small><p>${esc(e.text)}</p>${href}</details>`;
  }
  const stepLabel=s=>s.tool==='markers'?l.markers:['construction','report','metric','markers','statistics','plot'].includes(s.tool)?esc(s.description):l[s.tool]+(s.query?' · '+esc(s.query):'')+(s.window!=null?' ±'+s.window:'')+(s.n?' · '+s.n:'')+(s.minimum?' · ≥ '+s.minimum:'')+(s.sort?' · '+esc(s.sort)+' (−'+s.left+', +'+s.right+')':'');
  function recoveryActions(j){
    const fallback=j.recovery, retry=btn('retry',t('重试原问题','Retry request'),'compact');
    if(fallback==='replaceMarkers')return small(t('将新建一项标注任务，可在研究任务里切回此前结果。','A separate task will be created. You can reopen earlier results.'));
    if(j.status==='disabled')return btn('carry:tools',t('检查工具设置','Check tools'),'link');
    if(j.status==='needsCorpus'||j.status==='needsReference'||j.reply?.unsupported.includes('keywords'))return btn('carry:corpus',t('添加材料并保留问题','Add files and keep request'),'link');
    if(fallback==='privateGuide')return small(t('你的资料只保存在本机。如需模型参考文献，可在系统设置中允许分享相关片段。','Your sources stay local. Allow excerpt sharing in System to use them with the model.'));
    if(fallback==='local')return small(t('模型没有提供可用方案，已改用本机可核验的方法。','The model did not produce a usable plan. Using a local method.'));
    if(!['insufficient','failed'].includes(j.status)&&!fallback&&!j.reply?.unsupported.includes('other'))return '';
    const line=fallback==='offline'?t('本机还不能独立完成这个任务。可以连接模型拆分步骤，或补充一条例子。','Connect a model to plan this task or provide a worked example.'):
      fallback==='model'?t('模型未返回可验证的答复。已保留原问题和已有结果，检查连接后可重试。','The model response could not be verified. Your question and existing results are kept. Check the connection and retry.'):
      j.status==='failed'?t('这次结果未通过检查，已有结果已保留。','This run failed validation. Prior results are intact.'):
      t('还没有能验证的答案。请补充判定依据或一个期望结果的例子，也可以换模型重试。','No verifiable answer yet. Add criteria, an example of the expected result or try a different model.');
    return `<div class="rescue">${small(line)}<div class="actions">${j.question?retry+btn('revise',t('补充条件','Refine request'),'link')+btn('carry:model',d.model?t('切换模型','Switch model'):t('连接模型','Connect a model'),'link')+btn('carry:knowledge',t('补充资料','Add sources'),'link'):''}</div></div>`;
  }
  function consultation(j){
    const q=j.inquiry;
    const options=q.choices.map((x,i)=>btn('answerChoice:'+i,esc(x)+ic('next',14),'prompt')).join('');
    const offline=!d.model;
    const needsSource=!q.choices.length&&/论文|原文|文献|paper|source/i.test(q.question);
    return `<div class="bubble">${esc(j.question)}</div>
      <h3 class="status">${ic('spark')}${t('一起确定研究范围','Choose the focus')}</h3>
      <div class="askScope"><p>${esc(q.question)}</p>${q.why?small(esc(q.why)):''}
      ${options}${(q.choices.length&&j.kind!=='paper'||!j.kind&&!offline&&!needsSource&&!q.needsModel)?btn('delegatePlan',t('按你的建议来','Use your recommendation'),'link'):''}
      ${small(t('也可以直接在下方说你的想法。','Or tell me in your own words.'))}</div>
      ${j.recovery==='privateGuide'?small(t('当前资料只保存在本机。可在系统设置里允许分享相关片段。','Your sources are private. Enable sharing of relevant excerpts in System.'))+btn('go:system',l.system,'link'):''}
      ${offline&&!j.kind?btn('go:model',t('连接模型，继续分析','Connect a model to continue'),'link'):''}
      ${needsSource||j.kind==='paper'?btn('carry:knowledge',t('添加参考论文','Add a paper'),'link'):''}`;
  }
  function methodCard(s,ready){
    const items=s.layers.map(x=>`<div class="planItem"><b>${esc(x.name)}</b>
      <p>${esc(x.guide||x.labels.join(zh?'、':', '))}</p>
      ${x.include?small(t('例如，','Include · ')+esc(x.include)):''}${x.exclude?small(t('排除 · ','Exclude · ')+esc(x.exclude)):''}</div>`).join('');
    const n=d.markers?.remaining||0;
    return `<div class="methodCard"><b>${t('我会这样分析','My approach')}</b>
      ${s.description!==d.job?.question?`<p>${esc(s.description)}</p>`:''}
      ${items}
      <ol><li>${t('逐句定位原文里的标记，保留出处。','Locate each expression and keep its source.')}</li>
      <li>${t('结合语境判断，单独列出有疑问的句子。','Check context and flag ambiguous sentences.')}</li>
      <li>${t('汇总标记次数和涉及句数，生成可导出的明细。','Count markers and distinct sentences, then prepare the export.')}</li></ol>
      ${ready&&n&&d.model&&d.enabled.includes('markers')&&d.tab==='markers'?`${small(t('同意后将研究要求、判断方法和剩余 '+n+' 句原文分批发给 '+d.model+'，可能产生费用。可中途停止。','Send the request, method and '+n+' remaining sentences to '+d.model+' in batches. Fees may apply. You can stop between batches.'))}
      ${btn('startCoding',t('同意并开始标注','Send and annotate'),'primary')}`:''}
      ${ready&&d.model&&d.tab!=='markers'?btn('examplesMarkers',t('返回标注任务','Return to annotation'),'link'):''}
      ${ready&&!d.model?btn('go:model',t('连接模型，继续标注','Connect a model to annotate'),'primary'):''}
      ${btn('adjustPlan',t('我想调整一下','Refine the plan'),'link')}</div>`;
  }
  function answer(j){
    if(j.inquiry?.question)return consultation(j);
    const stages=[['identify',t('识别研究需求','Identify the task')],['retrieve',t('查找相关资料','Consult sources')],['plan',t('制定分析计划','Plan analysis')],['confirm',t('确认执行方案','Confirm plan')],['trial',t('用样例试算','Test on examples')],['repair',t('修正方法并重新试算','Revise and retest')],['execute',t('分析材料','Analyze files')],['check',t('检查分析结果','Check results')],['deliver',t('更新工作台','Update results')]];
    const r=j.reply,waiting=j.status==='waiting',done=j.status==='complete';
    const marked=done&&r.steps.some(s=>s.tool==='markers')&&d.markers;
    const needsReview=done&&r.steps.some(step=>step.tool==='construction')&&d.construction[0]?.pending;
    const steps=(r?.steps||[]).map(s=>{
      if(s.tool==='markers'&&waiting&&s.layers.length)return methodCard(s,false);
      if(s.tool==='markers'&&marked){
        const left=marked.remaining;
        const coded=d.counts.markers-left,flags=marked.statuses.uncertain||0;
        return `<p>${coded?t('共 '+d.counts.markers+' 句，已标注 '+coded+' 句，'+flags+' 句有疑问。',coded+' of '+d.counts.markers+' sentences coded, '+flags+' uncertain.'):t('已整理 '+d.counts.markers+' 句，接下来按语境逐句判断。',d.counts.markers+' sentences ready for review in context.')}</p>
          ${!d.steps.markers.layers.length?small(t('我会根据你的回答拟定方案。','I’ll build the plan from your replies.')):left?methodCard(d.steps.markers,true):small(t('标注已完成，分类统计和明细可以直接导出。','Annotations and counts are ready to export.'))+btn('adjustPlan',t('调整研究范围','Refine the scope'),'link')}`;
      }
      if(s.tool==='construction'&&done){
        const a=d.construction[0];
        return `<p>${t('找到 '+a.candidates+' 处候选。已计入 '+a.included+' 处，排除 '+a.excluded+' 处。','Found '+a.candidates+' candidates. Included '+a.included+' and excluded '+a.excluded+'. ')}${a.pending?t('还有 '+a.pending+' 处待核对。','There are '+a.pending+' pending.'):t('结果已更新，可以导出。','Results are ready to export.')}</p>`;
      }
      return `<div class="step">${ic('analysis',15)}${stepLabel(s)}${done?' · '+num(d.counts[s.tool])+t(' 行',' rows'):''}</div>`;
    }).join('');
    const preview=done&&d.tab===r.steps.at(-1)?.tool&&d.table&&!d.table.page&&!d.table.find&&!['construction','markers'].includes(d.tab)?d.table:null;
    const summary=preview?.rows.slice(0,3).map(row=>{
      const omit=['match_index','rank','token_position','match_start','sentence','rule','verdict','reason','n','hit'];
      const fields=preview.columns.map((k,i)=>[k,row[i]]).filter(([k,v])=>!omit.includes(k)&&v!==''&&v!=null);
      if(d.tab==='statistics'&&preview.columns[0]==='group')return (l[row[0]]||esc(row[0]))+' · '+num(row[2])+t(' 次',' hits')+' · '+num(row[3])+' / 1M';
      if(d.tab==='kwic')return esc(row.slice(2).join(' '));
      if(d.tab==='metric'||(d.tab==='report'&&d.steps.report?.source==='metric'&&preview.columns[3]==='value'))return (d.steps.metric?.unit==='corpus'?t('全部材料','All files'):esc(row[0]))+' · '+esc(row[2])+' '+(typeof row[3]==='number'?Number(row[3].toFixed(5)):esc(row[3]));
      return fields.slice(0,3).map(([k,v])=>`${cols[k]||esc(k)} ${typeof v==='number'?(k==='relative_frequency'?num(v*100)+'%':num(v)):esc(String(v).slice(0,60))}`).join(' · ');
    }).join('<br>');
    const pipeline=stages.filter(([k])=>j.stages.includes(k)||waiting&&k!=='repair'&&(k!=='trial'||r.steps.some(s=>s.program))).map(([k,v],i)=>{
      const ok=j.stages.includes(k),active=waiting&&k==='confirm';
      return `<li class="${ok?'done':active?'current':''}"><i>${ok?ic('tick',12):i+1}</i>${v}</li>`;
    }).join('');
    return `${j.question?`<div class="bubble">${esc(j.question)}</div>`:''}
      <h3 class="status">${ic('spark')}${marked?(marked.remaining===d.counts.markers?t('标注方案','Annotation plan'):t('逐句标注进度','Annotation progress')):j.recovery&&['clarify','insufficient','answered'].includes(j.status)?t('还需一步','Next step'):needsReview?t('已提取候选，等待核对','Candidates ready for review'):done&&r.remaining.length?t('已完成部分分析','Partially completed'):j.status==='answered'&&j.evidence.some(e=>e.kind==='result')?t('结果解读','Interpretation'):l[j.status]||l.failed}</h3>
      ${(r?.advice||[]).map(a=>`<p>${esc(a.text)} <b class="cite">${a.sources.map(i=>'['+i+']').join(' ')}</b></p>`).join('')}
      ${(r?.questions||[]).map(q=>`<p>${q==='example'?t('想查哪种句型？请给一句例子，或在模型中连接自己的服务来理解更复杂的问题。','Give an example of the pattern or connect a model for a more complex request.'):q==='kwicParams'?t('请写明检索词和单侧窗口，例如“检索 climate 的 KWIC，左右各 3 词”。','Include a token and a window, e.g. “Find KWIC for climate with a window of 3”.'):esc(q)}</p>`).join('')}
      ${(r?.remaining||[]).map(v=>`<p class="pending">${t('还需要处理','Still needed')} · ${esc(v)}</p>`).join('')}
      ${r?.unsupported.includes('keywords')?small(l.needsReference):''}
      ${recoveryActions(j)}
      ${steps?`<div class="steps">${steps}</div>`:''}
      ${summary?`<p class="answerPreview">${summary}</p>`:''}
      ${done&&d.construction.length&&r.steps.some(x=>x.tool==='construction')&&d.tab!=='construction'?btn('examples',t('查看和核对例句','Review examples'),'link'):''}
      ${waiting||done?`<details class="progress"><summary>${t('查看处理步骤','View steps')}</summary><ol>${pipeline}</ol></details>`:''}
      ${j.kind==='paper'&&waiting?small(t('请核对下方来源和执行步骤。确认后只在当前材料上计算。','Check the source and steps before running on your own files.')):''}
      ${waiting?`<div class="actions">${btn('approve',t('开始分析','Run plan'),'primary')}${btn('revise',t('修改需求','Revise'))}${btn('cancel',t('取消','Cancel'))}</div>`:''}
      ${done&&marked?btn('examplesMarkers',t('查看逐句标注','Open annotations')+ic('next',14),'link'):done?btn('go:analysis',t('查看分析结果','View results')+ic('next',14),'link'):''}
      ${j.evidence.length?`<div class="sources"><h4>${t('参考依据','Sources')}</h4>${j.evidence.map(source).join('')}</div>`:''}
      ${j.reading.length?`<div class="sources"><details><summary>${t('延伸阅读（仅题录，未用于作答）','Further reading (metadata only, excluded from evidence)')}</summary>${j.reading.map(v=>`<p><a href="${esc(v.doi)}" target="_blank" rel="noopener noreferrer">${esc(v.title)} ↗</a><br><small>${esc(v.by)} · ${esc(v.year)}</small></p>`).join('')}</details></div>`:''}`;
  }
  function chatHistory(){
    return d.turns.filter(turn=>turn.id!==d.job?.id).map(turn=>`<div class="pastTurn"><div class="bubble">${esc(turn.question)}</div>
      <strong>${turn.questions.length&&turn.steps.some(s=>s.tool==='markers')?t('讨论研究范围','Discuss the focus'):turn.status==='complete'&&turn.steps.some(s=>s.tool==='markers')?t('已准备标注方案','Annotation plan ready'):l[turn.status]||''}</strong>
      ${turn.steps.map((step,i)=>`<p>${stepLabel(step)}${i<turn.counts.length?' · '+num(turn.counts[i])+t(' 行',' rows'):''}</p>`).join('')}
      ${turn.remaining.map(x=>`<p>${esc(x)}</p>`).join('')}
      ${turn.advice.map(x=>`<p>${esc(x)}</p>`).join('')}
      ${turn.questions.filter(q=>!['kwicParams','example'].includes(q)).map(q=>`<p>${esc(q)}</p>`).join('')}</div>`).join('');
  }
  function resumeConversation(){
    if(d.resumeGoal)return `<h3>${t('接着刚才的研究','Resume your study')}</h3>
      <p style="white-space:pre-wrap">${esc(d.resumeGoal)}</p>
      ${d.model||d.resumeStudy?btn('resumeGoal',t('发送以上需求，继续讨论','Send this request and continue'),'primary'):btn('go:model',t('连接模型','Connect a model'),'link')}
      ${btn('editGoal',t('调整需求','Edit request'),'link')}`;
    if(d.tab==='markers'&&d.steps.markers?.layers.length&&d.markers?.remaining)return methodCard(d.steps.markers,true);
    if(d.tab==='markers'&&d.steps.markers&&!d.steps.markers.layers.length){
      return `<h3>${t('继续讨论研究范围','Continue planning')}</h3><p>${esc(d.steps.markers.description)}</p>
        ${d.model?btn('resumeBrief',t('把以上需求发给当前模型','Send this request to the current model'),'primary'):btn('go:model',t('连接模型','Connect a model'),'link')}`;
    }
    return small(t('项目已更新，可以继续提问。','The project has changed. Ask a follow-up.'));
  }
  const assistant=()=>`<div class="assistant">
    <div class="agenthead"><i>${ic('spark',20)}</i><div><h2>${t('研究助手','Research assistant')}</h2><small><span class="dot"></span>${esc(d.model||l.offline)}</small></div>
      ${d.turns.length?btn('clearChat',t('清空对话','Clear chat'),'link resetChat'):''}
      ${btn('mobileClose',ic('close'),'mobile')}</div>
    <div class="thread">${chatHistory()}<div class="latest">${d.job?answer(d.job):d.turns.length?resumeConversation():`<h3>${t('可以这样问我','Try asking me')}</h3>
      ${small(t('选择一个例子，改成自己的问题。','Select an example and adapt it to your study.'))}
      
      ${prompts.map((v,i)=>btn('prompt:'+i,esc(v)+ic('next',14),'prompt')).join('')}
    ${d.provider==='offline'?`<div class="localnote">${ic('book',16)}<span>${t('本机可完成常见检索。想让助手理解更复杂的要求或核对例句，可连接自己的模型。','Local search handles common tasks. Connect a model for custom study designs and example review.')}</span></div>${btn('go:model',t('连接模型','Connect model')+ic('next',14),'link')}`:''}`}</div>
    </div><div class="composer"><div class="row autoSettings"><label class="autoRun"><input type="checkbox" id="autoRun" ${ui.autoRun?'checked':''}>${t('自动运行本机分析','Run local analyses automatically')}</label>${ui.page==='analysis'&&d.excerpt?btn('discuss',t('解读本表','Discuss results'),'link'):''}</div><form id="ask"><textarea required maxlength="1200" rows="3" aria-label="${t('研究问题','Research question')}" placeholder="${ui.refine?t('告诉我想改变什么，例如「只看作者本人」','Describe a change, e.g. “Only the author”'):d.job?.inquiry?.question?t('说说你的想法，或让我来决定…','Reply, or ask me to decide…'):t('输入研究问题或分析需求…','Ask a question or request an analysis…')}">${esc(ui.draft)}</textarea>
      <div class="row"><small>${d.provider==='offline'?t('本机处理','On device'):t('模型可参考本项目近期对话','Includes recent project chat')}</small><button class="primary" aria-label="${t('发送','Send')}" title="Enter">${ic('send',18)}</button></div></form></div></div>`;
  const errors={
    programRuntime:t('计算方法无法在时限内正常运行，保留了上一次结果。','The calculation did not finish successfully. Previous results are unchanged.'),
    programOutput:t('计算结果格式有误，未更新结果。','Unexpected calculation output. Previous results are unchanged.'),
    programSpan:t('检索位置与原文不符，未更新结果。','The returned positions did not match the text.'),
    programTests:t('方法未通过样例测试，未写入新结果。可以补充一条正例和反例。','The method failed an example test. Try adding one positive and one negative example.'),
    programSize:t('这批材料超过单次自定义分析的容量，请分批处理。','These files exceed the custom analysis limit. Try smaller batches.'),
    programMissing:t('本机缺少自定义分析组件，请更新项目依赖。','Install the project dependencies for custom calculations.'),
    longExample:t('本组含超长例句，请先手动核对超过 3,000 字符的条目。','Review examples longer than 3,000 characters manually first.'),
    alreadyDone:t('已打开上次结果。可以继续指定筛选条件，或核对待定例句。','Reopened your results. Refine the selection or review pending examples.'),
    noPrevious:t('当前没有可继续的任务，请先描述研究需求。','No active task. Describe what you want to study.'),
    needsChange:t('已保留原问题。请补充一个关键条件、添加依据或切换模型后重试。','Your request is saved. Add a criterion, a source or try a different model.'),
    layers:t('当前方案需要调整，我会在对话里继续帮你梳理。','Let’s refine the plan in chat.'),
    markerSpan:t('请核对原文、出现次序和类别。同一处在同一体系只能选一类。','Check the exact text, occurrence and category. One label per span in each layer.'),
    localPlan:t('模型未能生成方案，已提供可核对的本机方案。','Model unavailable. Check the proposed local plan.'),
    tagger:t('缺少本机英文标注模型，请安装项目语言包。','Install the English tagging data for this search.'),
    consent:t('请连接模型并确认要提交的例句。','Connect a model and confirm the examples to send.'),
    encrypted:t('无法读取加密文件，请使用未加密的副本。','Please provide an unencrypted copy.'),
    pattern:t('没有识别出要找的句型，请提供一句例子。','Please provide an example sentence.'),
    storageError:t('本机知识库无法写入，请检查数据目录的读写权限。','The local knowledge folder is not writable. Check folder permissions.'),
    modelError:t('模型请求失败，请核对密钥、模型名称和响应格式。','Model request failed. Check your key, model ID and response format.'),
    size:t('请上传非空且不超过 20 MB 的文件。','Choose a nonempty file up to 20 MB.'),
    noText:t('没有识别出文字，请换一张更清晰的图片或文件。','No text found. Try a clearer scan.'),
    format:t('不支持此文件格式。','Unsupported file type.'),duplicate:t('该分区已有相同内容，已跳过。','Duplicate skipped in this collection.'),
    noTokens:t('未找到可分析的英文词，请检查语料和预处理设置。','No English tokens found. Check the corpus and preprocessing.'),
    overlap:t('设置没有保存，请重试。','Settings were not saved. Try again.'),
    stale:t('任务已变更，请重新提交问题。','The plan changed. Resubmit your question.'),
    private:t('仅找到未授权共享的资料，未调用模型。','Only private sources matched. No model request was sent.'),
    fallback:t('语义检索暂不可用，已使用词项检索。','Semantic search unavailable. Used lexical retrieval.'),
    quality:t('结果未通过一致性检查，未写入工作台。','The result failed validation and was not published.'),
    params:t('请检查参数，检索词须为单个英文词，搭配窗口不能两侧均为零。','Check parameters. Use one English token and a nonzero collocation span.'),
    corpusError:t('材料读取失败，请确认文件完整、可打开且未加密。','Check that the file opens and is not encrypted.'),
    documentError:t('没有导入成功，请检查文件是否清晰、完整且未加密。','Check file quality and encryption.'),
    taskError:t('本次任务未完成，请检查研究问题或模型配置。','Task failed. Check the request or model configuration.'),
    error:t('操作未完成，请检查输入后重试。','Action failed. Review the inputs and try again.')
  };
  function toast(message,error=false){
    const e=root.querySelector('.toast');
    if(!e)return;
    e.textContent=message;e.className='toast'+(error?' warn':'');
    clearTimeout(ui.timeout);ui.timeout=setTimeout(()=>e.hidden=true,5000);e.hidden=false;
  }
  function busy(message){
    ui.busy=true;const a=root.querySelector('.busy');a.hidden=false;
    a.querySelector('span').textContent=message;
    root.querySelector('.layout').inert=true;
  }
  function send(op,params={}){
    if(ui.busy)return;
    ui.last=op;
    if(op!=='review'&&op!=='annotate')ui.batch=false;
    ui.scroll=root.querySelector('main')?.scrollTop||0;
    if(['manual','new','switch','confirm','table','openRun'].includes(op))ui.scroll=0;
    if(['new','switch'].includes(op))ui.filterOpen=false;
    busy(op==='upload'?t('正在整理参考资料…','Preparing references…'):op==='corpus'?t('正在识别文字并整理材料…','Reading and preparing files…'):op==='annotate'?t('正在逐句标注…','Annotating sentences…'):op==='review'?t('正在核对例句…','Checking examples…'):op==='ask'?t('正在检索资料并分析问题…','Retrieving sources and planning…'):t('正在处理…','Working…'));
    setTriggerValue('action',{op,...params});
    if((op==='review'||op==='annotate')&&ui.batch){
      const progress=root.querySelector('.busy>div');
      progress.querySelector('span').textContent=op==='annotate'?t('正在标注，还剩 '+d.markers.remaining+' 句','Annotating, '+d.markers.remaining+' left'):t('正在核对，还剩 '+d.unreviewed+' 处','Checking examples, '+d.unreviewed+' left');
      progress.insertAdjacentHTML('beforeend',btn('stopReview',t('停止后续核对','Stop after batch')));
    }
  }
  function draw(){
    const page=ui.page;
    root.innerHTML=`<div class="layout ${ui.mobile||''}" lang="${d.lang}">
      <div class="shade" data-act="mobileClose"></div>${left()}
      <main><div class="head"><div>${btn('menu',ic('menu'),'mobile')}<h1>${l[page]}</h1>${d.sample&&pages.includes(page)?badge(t('示例','Demo')):''}</div>
      <div>${page==='analysis'&&(d.valid||d.markers)?btn('export',ic('export',16)+`<span>${t('导出','Export')}</span>`,'compact'):''}${btn('chat',ic('spark'),'mobile')}</div></div>
      <div class="content">${center()}</div></main>${assistant()}</div>
      <div class="toast" role="status" hidden></div><div class="busy" hidden><div><i></i><span></span></div></div>
      ${ui.dialog==='editSentence'&&d.markers?editSentence():ui.dialog==='reader'&&d.source?reader():ui.dialog==='export'?`<div class="overlay">${exportForm(true)}</div>`:ui.dialog?`<div class="overlay"><form id="dialog"><h3>${ui.dialog==='annotate'?t('让模型逐句标注？','Send sentences for annotation?'):ui.dialog==='discuss'?t('发送以下结果给模型？','Send these results to your model?'):ui.dialog==='expand'?t('改为检查所有句子？','Check every sentence?'):ui.dialog==='clearChat'?t('清空对话？','Clear chat?'):ui.dialog==='removeGroup'?t('全部移除？','Remove all?'):ui.dialog==='review'?t('让模型核对这些例句？','Review with the model?'):ui.dialog==='new'?t('新建研究项目','New research project'):t('确定移除这份文件？','Remove this file?')}</h3>
        ${ui.dialog==='new'?input('name',t('项目名称','Project name'),'','required maxlength="60" pattern=".*\\S.*"')+small(t('新项目仅保留在当前会话。','Projects last for this session.')):small(esc(ui.filename))}
        ${ui.dialog==='discuss'?`<pre class="shareView">${esc(d.excerpt)}</pre>`:''}
        <div class="actions">${btn('dismiss',t('取消','Cancel'))}${save(ui.dialog==='annotate'?t('同意并标注','Send and annotate'):ui.dialog==='discuss'?t('发送并解读','Send and interpret'):ui.dialog==='expand'?t('列出全部句子','List all sentences'):ui.dialog==='clearChat'?t('清空','Clear'):ui.dialog==='review'?t('同意并核对','Send and review'):ui.dialog==='new'?t('创建','Create'):t('确认移除','Remove'))}</div></form></div>`:''}`;
    root.querySelector('main').scrollTop=ui.scroll||0;
    const thread=root.querySelector('.thread'),latest=thread.querySelector('.latest');
    if(d.turns.length)thread.scrollTop=Math.min(thread.scrollHeight-thread.clientHeight,latest.getBoundingClientRect().top-thread.getBoundingClientRect().top-15);
    if(ui.dialog==='reader'&&d.source)focusHit(d.source.index);
    if(ui.dialog)root.querySelector('#dialog input')?.focus();
  }
  function go(page){
    ui.page=page;ui.scroll=0;ui.mobile='';ui.provider=null;draw();
  }
  root.onclick=e=>{
    const el=e.target.closest('[data-act]');
    if(el?.dataset.act==='stopReview'){ui.batch=false;el.disabled=true;el.textContent=t('本轮结束后停止','Stopping after this batch');return;}
    if(!el||ui.busy)return;
    const [act,v]=el.dataset.act.split(':');
    if(act==='makePlot')return send('ask',{question:t('把这组结果画成条形图','Plot these results as a bar chart'),autoRun:ui.autoRun});
    if(act==='savePlot'){
      const svg=root.querySelector('#studyPlot'),link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)],{type:'image/svg+xml;charset=utf-8'}));
      link.download='CorpusPilot.svg';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);return;
    }
    if(act==='go')return go(v);
    if(act==='statusFilter')return send('table',{tab:'markers',find:v});
    if(act==='answerChoice'||act==='delegatePlan'){
      const question=act==='delegatePlan'?t('按你的建议来','Use your recommendation'):d.job.inquiry.choices[Number(v)];
      ui.draft='';ui.refine=false;return send('ask',{question,autoRun:ui.autoRun,replyTo:d.job.id});
    }
    if(act==='startCoding'){
      ui.page='analysis';ui.mobile='';ui.batch=true;ui.dialog=null;
      return send('annotate',{consent:true,all:true,revision:d.revision});
    }
    if(act==='adjustPlan'){
      if(!d.job&&d.steps.markers&&!ui.draft)ui.draft=(t('逐句标注，','Annotate sentences. ')+d.steps.markers.description).slice(0,1000)+'\n';
      ui.refine=true;if(window.innerWidth<=760)ui.mobile='chat';
      draw();root.querySelector('#ask textarea').focus();return;
    }
    if(act==='resumeGoal')return send('resumeGoal',{consent:true,revision:d.revision,autoRun:ui.autoRun});
    if(act==='editGoal'){ui.draft=d.resumeGoal;draw();root.querySelector('#ask textarea').focus();return;}
    if(act==='resumeBrief')return send('ask',{question:d.steps.markers.description,autoRun:ui.autoRun});
    if(act==='designMethod')return send('designMethod',{consent:true,revision:d.revision});
    if(act==='retry')return send('ask',{question:d.job.question,autoRun:ui.autoRun});
    if(act==='carry'){ui.draft=d.job.question;return go(v);}
    if(act==='editMarks'){ui.sid=Number(v);ui.dialog='editSentence';ui.scroll=root.querySelector('main').scrollTop;draw();return;}
    if(act==='removeField'){el.closest('.markFields').remove();return;}
    if(act==='addMark'){el.parentNode.insertAdjacentHTML('beforebegin',markerFields());return;}
    if(act==='confirmSentence'){
      const sid=Number(v),markers=d.markers.marks[sid].map(({start,end,...m})=>m);
      return send('confirmSentence',{revision:d.revision,item:{sid,markers}});
    }
    if(act==='annotate'){
      ui.dialog='annotate';ui.scroll=root.querySelector('main').scrollTop;ui.all=v==='all';
      const n=ui.all?d.markers.remaining:1;
      ui.filename=t('将把研究要求、分类标准和 '+n+' 句原文发给 '+d.model+'，不发送文件名。'+(ui.all?'分批发送，可能涵盖全部语料，可中途停止。':'')+'校验失败时可能改为单句重试，可能产生费用。完成后自动汇总，疑难句单独列出。',
        'Send the request, categories and '+n+' sentences to '+d.model+' without file names. '+(ui.all?'Batches may cover the whole corpus. You can stop between batches. ':'')+'Invalid batches may be retried one sentence at a time. Charges may apply. Results are summarized automatically with uncertain cases flagged.');
      draw();return;
    }
    if(act==='examplesMarkers'){ui.page='analysis';ui.mobile='';return send('table',{tab:'markers'});}
    if(act==='examples'){ui.page='analysis';ui.mobile='';return send('table',{tab:'construction'});}
    if(act==='tab')return send('table',{tab:v});
    if(act==='filterOpen'){ui.scroll=root.querySelector('main').scrollTop;ui.filterOpen=true;draw();root.querySelector('#find input').focus();return;}
    if(act==='filterClear'){ui.filterOpen=false;return send('table',{tab:d.tab});}
    if(act==='filter')return send('table',{tab:'construction',find:v});
    if(act==='scope'){ui.scope=v;draw();return;}
    if(act==='language')return send('language',{lang:zh?'en':'zh'});
    if(act==='next'||act==='prev')return send('table',{tab:d.tab,find:d.table.find,page:d.table.page+(act==='next'?1:-1)});
    if(act==='prompt'||act==='revise'){
      ui.draft=act==='prompt'?prompts[Number(v)]:d.job.question;
      if(window.innerWidth<=760)ui.mobile='chat';
      draw();
      const text=root.querySelector('#ask textarea');text.focus();text.setSelectionRange(text.value.length,text.value.length);return;
    }
    if(act==='focus'){ui.refine=false;
      if(window.innerWidth<=760)ui.mobile='chat';
      draw();root.querySelector('#ask textarea').focus();return;
    }
    if(act==='clean')return send('clean',{slot:v,id:el.dataset.id});
    if(act==='mark')return send('mark',{hit:Number(el.dataset.id),label:v,revision:d.revision});
    if(act==='review'){
      ui.dialog='review';ui.scroll=root.querySelector('main').scrollTop;
      ui.all=v==='all';
      const n=ui.all?d.unreviewed:d.table.rows.filter(row=>row[6]==='pending').length;
      ui.filename=(d.steps.construction.pattern==='SENTENCE'?t('你选择了逐句检查，全部核对可能会把整份材料逐句发给模型。','A full review may send your entire corpus one sentence at a time. '):'')+t('将向 '+d.model+' 发送 '+n+' 条待核对例句、匹配词和判断标准，预计请求 '+Math.ceil(n/12)+' 次，可能产生费用。你可以中途停止，也可以修改结果。','Send '+n+' examples, matched spans and criteria to '+d.model+' in about '+Math.ceil(n/12)+' requests. Charges may apply. You can stop or override decisions.');
      draw();return;
    }
    if(act==='approve'||act==='cancel'){
      if(act==='approve'){ui.page='analysis';ui.mobile='';}
      return send('confirm',{job:d.job.id,approved:act==='approve'});
    }
    if(act==='discuss'){
      ui.dialog='discuss';ui.scroll=root.querySelector('main').scrollTop;
      ui.discussion=ui.draft.trim()||t('请解读这份结果，说说主要发现、局限和下一步。','Explain the findings, limitations and next steps.');
      ui.filename=d.model+' · '+ui.discussion;draw();return;
    }
    if(act==='expand'){
      ui.dialog='expand';ui.scroll=root.querySelector('main').scrollTop;
      ui.filename=t('将按原来的判断标准列出所有句子，替换本次检索和核对记录。原文件不受影响。','List all sentences using the same criteria. This replaces the current search and its decisions. Your files stay unchanged.');
      draw();return;
    }
    if(act==='clearChat'||act==='removeGroup'){
      ui.dialog=act;ui.item=v;ui.scroll=root.querySelector('main').scrollTop;
      const n=v==='all'?Object.values(d.materials).reduce((n,x)=>n+x.length,0):d.materials[v]?.length;
      ui.filename=act==='clearChat'?t('清空本项目的对话和任务记录，保留材料与分析结果。','Clear this project’s chat and task history. Files and results stay.'):
        t('将从当前项目移除 '+n+' 份'+(v==='target'?'研究':v==='reference'?'对比':'')+'材料，相关结果和任务记录会重置。电脑上的原文件会保留。','Remove '+n+' files from this project and reset analysis results. Original files stay on disk.');
      draw();return;
    }
    if(['new','delete','remove'].includes(act)){
      ui.dialog=act;ui.item=v;ui.itemId=el.dataset.id;ui.filename=act==='delete'?d.docs.find(x=>x.id===v&&x.scope===ui.scope)?.name:d.materials[v]?.find(x=>x.id===ui.itemId)?.name||d.files[v]?.name;
      draw();return;
    }
    if(act==='dismiss'){ui.dialog=null;draw();return;}
    if(act==='menu'||act==='chat'||act==='mobileClose'){ui.mobile=act==='mobileClose'?'':act;draw();return;}
    if(act==='forget'){ui.provider=null;return send('forget');}
    if(act==='export'){ui.scroll=root.querySelector('main').scrollTop;ui.dialog='export';draw();return;}
    if(act==='selectSheets'||act==='onlyFrequency'){
      const boxes=Array.from(root.querySelectorAll('#sheets [name=sheet]')),all=boxes.every(box=>box.checked);
      boxes.forEach(box=>box.checked=act==='onlyFrequency'?box.value==='Frequencies':!all);
      syncSheets();return;
    }
    if(act==='read')return send('read',{term:el.dataset.term,document:el.dataset.document,position:Number(el.dataset.position),exact:el.dataset.exact==='true'});
    if(act==='hit')focusHit(ui.hit+(v==='next'?1:-1));
  };
  function syncSheets(){
    const boxes=Array.from(root.querySelectorAll('#sheets [name=sheet]'));
    root.querySelector('#sheets [type=submit]').disabled=!boxes.some(x=>x.checked);
    root.querySelector('#sheets [data-act=selectSheets]').textContent=boxes.every(x=>x.checked)?t('全不选','None'):t('全选','All');
  }
  root.oninput=e=>{
    if(e.target.tagName==='TEXTAREA')ui.draft=e.target.value;
    if(e.target.name==='base')root.querySelector('[name="secret"]').value='';
  };
  root.onkeydown=e=>{
    if(e.key==='Escape'&&(ui.dialog||ui.mobile)){ui.dialog=null;ui.mobile='';draw();}
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.target.tagName==='TEXTAREA'){
      e.preventDefault();e.target.form.requestSubmit();
    }
  };
  root.onsubmit=e=>{
    e.preventDefault();
    const f=e.target,o=Object.fromEntries(new FormData(f)),v=key=>Object.hasOwn(o,key);
    if(f.id==='editSentence'){
      const markers=Array.from(f.querySelectorAll('.markFields'),x=>{
        const [i,j]=x.querySelector('[name=code]').value.split(',').map(Number),layer=d.steps.markers.layers[i];
        return {layer:layer.name,label:layer.labels[j],text:x.querySelector('[name=term]').value.trim(),occurrence:Number(x.querySelector('[name=occurrence]').value),reason:x.querySelector('[name=reason]').value};
      });
      const source=d.table.rows.find(r=>r[0]===ui.sid)[3],seen=new Set();
      for(const m of markers){
        let pos=-1;
        for(let i=0;i<m.occurrence;i++){pos=source.indexOf(m.text,pos+1);if(pos<0)return toast(errors.markerSpan,true);}
        const key=JSON.stringify([pos,m.text,m.layer]);
        if(!m.text||seen.has(key))return toast(errors.markerSpan,true);
        seen.add(key);
      }
      ui.dialog=null;root.querySelector('.overlay')?.remove();
      return send('confirmSentence',{revision:d.revision,item:{sid:ui.sid,markers}});
    }
    if(f.id==='sheets'){
      const sheets=new FormData(f).getAll('sheet');if(!sheets.length)return;
      ui.dialog=null;root.querySelector('.overlay')?.remove();
      return send('export',{sheets});
    }
    if(f.id==='dialog'){
      const act=ui.dialog;ui.dialog=null;
      if(act==='annotate'){ui.batch=ui.all;root.querySelector('.overlay')?.remove();return send('annotate',{consent:true,all:ui.all,single:!ui.all,revision:d.revision});}
      if(act==='review'){
        ui.batch=ui.all;
        root.querySelector('.overlay')?.remove();
        return send('review',{consent:true,all:ui.all,revision:d.revision});
      }
      if(act==='discuss'){ui.draft='';return send('discuss',{question:ui.discussion,consent:true,revision:d.revision});}
      if(act==='expand')return send('expand',{revision:d.revision});
      if(act==='clearChat'){ui.draft='';return send('clearChat');}
      if(act==='removeGroup')return ui.item==='all'?send('clearCorpus'):send('removeCorpus',{slot:ui.item});
      if(act==='new'){ui.page='home';ui.mobile='';return send('new',{name:o.name});}
      if(act==='delete')return send('deleteDoc',{id:ui.item,scope:ui.scope});
      return send('removeCorpus',{slot:ui.item,id:ui.itemId});
    }
    if(f.id==='ask'){
      const question=f.querySelector('textarea').value.trim();if(!question)return;
      const refine=!!ui.refine;ui.refine=false;ui.draft='';if(window.innerWidth<=760)ui.mobile='chat';return send('ask',{question,autoRun:ui.autoRun,refine});
    }
    if(f.id==='find')return send('table',{tab:d.tab,find:o.find.trim()});
    if(f.id==='run'){
      for(const k of ['window','minimum','n','left','right'])if(v(k))o[k]=Number(o[k]);
      return send('manual',{step:{tool:d.tab,...o}});
    }
    if(f.id==='tools')return send('tools',{enabled:ids.filter(v)});
    if(f.id==='preprocess')return send('preprocess',{lowercase:v('lowercase'),include_numbers:v('include_numbers'),stopwords_enabled:v('stopwords_enabled'),hyphen_handling:v('preserve')?'preserve':'split'});
    if(f.id==='system'){
      const values={share:v('share')};
      return send('system',{values});
    }
    if(f.id==='connect'){
      if(f.elements.secret)f.elements.secret.value='';
      ui.test=e.submitter?.value==='test';
      return send('connect',{...o,json:v('json'),test:ui.test});
    }
  };
  function nextFile(){
    if(!ui.queue.length)return;
    const {file,slot,scope}=ui.queue.shift();
    if(!file.size||file.size>20*1024*1024){ui.failed.push(file.name);toast(errors.size,true);return nextFile();}
    const reader=new FileReader();
    reader.onload=()=>{
      const args={name:file.name,data:reader.result.split(',')[1]};
      ui.file=file.name;
      if(slot==='docs')send('upload',{scope,...args});else send('corpus',{slot,append:true,...args});
    };
    reader.onerror=()=>{ui.failed.push(file.name);toast(errors.documentError,true);nextFile();};
    reader.readAsDataURL(file);
  }
  function enqueue(files,slot){
    if(ui.busy||!files.length)return;
    ui.failed=[];ui.queue=Array.from(files,file=>({file,slot,scope:ui.scope}));nextFile();
  }
  root.ondragover=e=>{if(e.target.closest('[data-drop]'))e.preventDefault();};
  root.ondrop=e=>{
    e.preventDefault();const area=e.target.closest('[data-drop]');
    if(area)enqueue(e.dataTransfer.files,area.dataset.drop);
  };
  root.onchange=e=>{
    const el=e.target;
    if(el.id==='runPicker')return send('openRun',{id:el.value,revision:d.revision});
    if(el.id==='moreResults'&&el.value)return send('table',{tab:el.value});
    if(el.id==='autoRun')ui.autoRun=el.checked;
    if(el.classList.contains('classify'))return send('mark',{hit:Number(el.dataset.id),label:'keep',category:el.value,revision:d.revision});
    if(el.name==='sheet')syncSheets();
    if(el.id==='docSelect')return send('read',{term:d.source.term,document:el.value,exact:d.source.exact});
    if(el.id==='provider'){ui.provider=el.value;draw();}
    if(el.id==='projects'){ui.page='home';ui.mobile='';send('switch',{index:Number(el.value)});}
    if(el.dataset.file){
      enqueue(el.files,el.dataset.file);el.value='';
    }
  };
  if(d.revision===ui.seen)return;
  ui.seen=d.revision;ui.busy=false;
  if(ui.last==='read')ui.dialog=d.source?'reader':null;
  if(ui.last==='connect'&&!d.notice&&(d.resumeGoal||d.tab==='markers'&&d.markers)){ui.page=d.resumeGoal?'home':'analysis';ui.mobile=window.innerWidth<=760?'chat':'';}
  if(ui.last==='designMethod'&&!d.notice&&d.job){ui.page='analysis';ui.mobile=window.innerWidth<=760?'chat':'';ui.scroll=0;}
  if(['ask','resumeGoal'].includes(ui.last)&&d.job?.status==='complete'&&!d.job.inquiry?.question){ui.page='analysis';ui.mobile=d.tab==='markers'&&window.innerWidth<=760?'chat':'';ui.scroll=0;}
  if(['switch','new','openRun','clearChat','connect','forget'].includes(ui.last))ui.refine=false;
  if(['new','switch'].includes(ui.last))ui.draft='';
  if(ui.last==='connect'&&!d.notice)ui.provider=null;
  if(ui.last==='ask'&&d.job?.status==='failed')ui.draft=d.job.question;
  if(ui.last==='ask'&&d.job?.status==='needsCorpus')ui.draft=d.job.question;
  draw();
  if(['review','annotate'].includes(ui.last)&&ui.batch){
    if(d.notice||!(ui.last==='annotate'?d.markers?.remaining:d.unreviewed))ui.batch=false;
    else {
      busy(t('正在准备下一组…','Preparing next batch…'));
      setTimeout(()=>{
        ui.busy=false;
        send(ui.last,{consent:true,all:true,revision:d.revision});
      },150);
    }
  }
  const newStudy=['ask','resumeGoal','confirm'].includes(ui.last)&&d.job?.status==='complete'&&d.job.reply?.steps.some(s=>s.tool==='markers');

  if(newStudy&&!d.notice&&d.model&&d.tab==='markers'&&!d.steps.markers.layers.length&&['','local'].includes(d.job.recovery)){
    send('designMethod',{consent:true,revision:d.revision});return;
  }
  if(d.notice==='offerMarkers'){
    ui.page='analysis';ui.mobile='';ui.scroll=0;draw();const trial=root.querySelector('[data-act="annotate:all"]');if(trial)trial.click();
    else if(!d.markers?.remaining)toast(t('所有句子已经处理，请复核或导出。','All sentences processed. Review or export them.'));
    else if(!d.model)toast(t('连接模型后，我可以继续自动标注。','Connect a model to continue annotation.'));
    else toast(t('回到对话，说说你想了解什么。','Tell the assistant what you want to learn.'));
  }else if(d.notice==='offerReview'){
    root.querySelector('[data-act="review:all"]')?.click();
  }else if(d.notice){
    const [code,detail]=d.notice.split('|');toast(detail||errors[code]||errors.error,code!=='alreadyDone');
    if(['upload','corpus'].includes(ui.last))ui.failed.push(ui.file);
  }else if(['tools','preprocess','system','connect','forget','upload','deleteDoc'].includes(ui.last)){
    toast(ui.last==='connect'&&ui.test?t('连接成功，已应用','Connection verified and applied'):ui.last==='upload'?t('文档已加入知识库','Document indexed'):t('已更新','Updated'));
  }
  if(['upload','corpus'].includes(ui.last)){
    if(ui.queue.length)setTimeout(nextFile,60);
    else if(ui.failed.length&&!d.notice)toast(t('以下文件未导入','Skipped files')+' · '+ui.failed.join(', '),true);
  }
  if(d.download&&ui.last==='export'){
    const bytes=Uint8Array.from(atob(d.download),c=>c.charCodeAt(0));
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
    a.download='CorpusPilot.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  }
}
