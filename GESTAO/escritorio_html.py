"""
Pagina do painel do ESCRITORIO: um arquivo HTML so, dados embutidos, filtros no navegador
(periodo, pessoa, digital x escritorio). Visual igual ao painel diario (painel_html.py).
"""
import json

import painel_html


def _css():
    p = painel_html.PAGINA
    return p[p.index('<style>') + 7:p.index('</style>')]


EXTRA_CSS = r"""
.filtros{position:sticky;top:0;z-index:4;background:var(--bg);padding:10px 0 12px;margin-bottom:14px;
border-bottom:1px solid var(--line);display:flex;flex-wrap:wrap;gap:10px 18px;align-items:flex-end}
.filtros fieldset{border:0;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.filtros legend,.filtros label.rot{font:600 10px var(--f-rot);letter-spacing:.1em;text-transform:uppercase;color:var(--t2);padding:0}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--surface)}
.seg button{border:0;background:none;color:var(--t2);font:500 12.5px var(--f-rot);padding:6px 11px;cursor:pointer}
.seg button+button{border-left:1px solid var(--line)}
.seg button[aria-pressed="true"]{background:var(--grafite);color:#F5F3EE}
.seg button:focus-visible,.filtros input:focus-visible,.filtros select:focus-visible{outline:2px solid var(--ouro);outline-offset:1px}
.filtros input[type=date],.filtros select{font:inherit;font-size:12.5px;padding:5px 8px;border:1px solid var(--line);
border-radius:8px;background:var(--surface);color:var(--t1)}
.subfiltros{display:flex;flex-wrap:wrap;gap:14px;margin:0 0 14px}
.subfiltros label{display:flex;flex-direction:column;gap:4px;font:600 10px var(--f-rot);letter-spacing:.1em;text-transform:uppercase;color:var(--t2)}
.subfiltros select{font:inherit;font-size:12.5px;padding:5px 8px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--t1);min-width:200px;text-transform:none;letter-spacing:0}
.subfiltros select:focus-visible{outline:2px solid var(--ouro);outline-offset:1px}
.periodo-txt{font-size:12px;color:var(--t3)}
.opc{font-size:12px;color:var(--t2);display:flex;gap:6px;align-items:center;margin:-4px 0 12px}
.heat{display:grid;grid-template-columns:44px repeat(17,1fr);gap:2px;font-size:10.5px;color:var(--t3)}
.heat div{height:22px;border-radius:3px;display:flex;align-items:center;justify-content:center}
.heat .c{background:var(--ouro)}
.heat .h{height:auto}
.busca{width:100%;max-width:420px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);
color:var(--t1);margin-bottom:8px;font:inherit}
td.neg{color:var(--bad)}td.pos{color:var(--good)}
.mini-bar{display:inline-block;height:8px;border-radius:0 4px 4px 0;background:var(--s1);vertical-align:middle;margin-right:6px}
@media print{.filtros{position:static}.lateral{display:none}main{margin-left:0}}
"""

CORPO = r"""
<div class="filtros" role="region" aria-label="Filtros do painel">
 <fieldset><legend>Período</legend>
  <div class="seg" id="presets">
   <button type="button" data-p="mes">Este mês</button><button type="button" data-p="mesant">Mês passado</button>
   <button type="button" data-p="7">7 dias</button><button type="button" data-p="30">30 dias</button>
   <button type="button" data-p="90">90 dias</button><button type="button" data-p="ano">Este ano</button>
   <button type="button" data-p="tudo">12 meses</button></div></fieldset>
 <fieldset><legend>De / até</legend><div style="display:flex;gap:6px">
  <input type="date" id="de" aria-label="Data inicial"><input type="date" id="ate" aria-label="Data final"></div></fieldset>
 <fieldset><legend>Negócio</legend><div class="seg" id="segmento">
  <button type="button" data-s="todos">Tudo</button><button type="button" data-s="off">Escritório</button>
  <button type="button" data-s="dig">Digital caminhoneiro</button></div></fieldset>
 <fieldset><label class="rot" for="pessoa">Advogado / pessoa</label>
  <select id="pessoa"><option value="">Todos</option></select></fieldset>
 <span class="periodo-txt" id="periodo-txt"></span>
</div>

<section id="resumo"><h2>Resumo do período</h2><div class="tiles" id="t-resumo"></div>
<p class="nota" id="nota-seg"></p></section>

<section id="iniciais" class="card"><h2>Iniciais protocoladas</h2>
<p class="nota">Conta a tarefa <b>PROTOCOLAR AÇÃO</b> (ou INICIAL PROTOCOLADA) concluída no período, uma vez por processo.
"Advogado" é o responsável do processo; "quem protocolou" é quem deu baixa na tarefa.
No <b>digital</b> o processo só entra no ADVBOX já protocolado e sem essa tarefa: conta a data do cadastro
("Cadastro no ADVBOX").</p>
<div class="tiles mini" id="t-ini"></div>
<div class="duas"><div><h3>Por advogado</h3><div id="ini-adv"></div></div><div><h3>Por tipo de ação</h3><div id="ini-tipo"></div></div></div>
<div class="duas"><div><h3>Quem protocolou</h3><div id="ini-quem"></div></div><div><h3>Por mês</h3><div id="ini-mes"></div></div></div>
<h3>Lista</h3><div id="ini-lista"></div></section>

<section id="atrasadas" class="card"><h2>Tarefas atrasadas</h2>
<label class="opc"><input type="checkbox" id="atr-periodo"> Só tarefas com data dentro do período selecionado
(desmarcado: todas as atrasadas de hoje)</label>
<div class="subfiltros"><label>Pessoa<select id="atr-f-pessoa"><option value="">Todas</option></select></label>
<label>Advogado do processo<select id="atr-f-adv"><option value="">Todos</option></select></label>
<label>Tipo de tarefa<select id="atr-f-tipo"><option value="">Todos</option></select></label></div>
<div class="tiles mini" id="t-atr"></div>
<div class="duas"><div><h3>Por pessoa</h3><div id="atr-pessoa"></div></div><div><h3>Por tempo de atraso</h3><div id="atr-faixa"></div></div></div>
<h3>Lista (urgentes primeiro, depois as mais antigas)</h3><div id="atr-lista"></div></section>

<section id="inadimplencia" class="card"><h2>Honorários em atraso</h2>
<label class="opc"><input type="checkbox" id="ina-periodo"> Só parcelas com vencimento dentro do período selecionado
(desmarcado: tudo que está vencido hoje)</label>
<p class="nota">Receita vencida e não paga no ADVBOX. O advogado vem do centro de custo do lançamento; quando o centro é
"ESCRITÓRIO", vem do responsável do processo vinculado.</p>
<div class="tiles mini" id="t-ina"></div>
<div class="duas"><div><h3>Por advogado</h3><div id="ina-adv"></div></div><div><h3>Por tempo de atraso</h3><div id="ina-faixa"></div></div></div>
<h3>Parcelas</h3><div id="ina-lista"></div></section>

<section id="financeiro" class="card"><h2>Financeiro: entradas e saídas</h2>
<p class="nota">Regime de caixa: lançamentos <b>pagos</b> no período (data de pagamento). Transferência entre contas,
aplicação e saldo inicial ficam fora.</p>
<div class="tiles mini" id="t-fin"></div>
<h3>Mês a mês</h3><div id="fin-mes"></div>
<div class="duas"><div><h3>Honorários recebidos por advogado</h3><div id="fin-adv"></div></div>
<div><h3>Entradas por categoria</h3><div id="fin-ent"></div></div></div>
<div class="duas"><div><h3>Saídas por categoria</h3><div id="fin-sai"></div></div>
<div><h3>A receber (em aberto, a vencer)</h3><div id="fin-receber"></div></div></div>
</section>

<section id="carteira" class="card"><h2>Carteira ativa por advogado</h2>
<p class="nota">Processos fora da etapa ARQUIVAMENTO, hoje (não depende do período). Cards da Fernanda Hammer contam para o
Dr. Álvaro.</p><div id="cart"></div></section>

<section id="acessos" class="card"><h2>Acessos ao ADVBOX (login)</h2>
<p class="nota">Da tela Gestão &gt; Registros de acesso do ADVBOX: por pessoa e por dia, o primeiro e o último login e o IP.
"No escritório" = IP usado por 3 ou mais pessoas no mesmo dia (a internet do escritório). Dias úteis sem acesso contam
seg a sex do período, até hoje. O login é da própria pessoa (a Fernanda Hammer e a Ana Ketlen aparecem com o nome delas).</p>
<div id="acs-aviso"></div><div class="tiles" id="t-acs"></div><div id="acs-tab"></div>
<h3>Dia a dia</h3><div id="acs-lista"></div></section>

<section id="atividade" class="card"><h2>Atividade no ADVBOX</h2>
<p class="nota">Horário de cada <b>baixa de tarefa ou comentário</b> por pessoa: mostra quando a pessoa produz, não só quando entra.</p>
<div id="atv-tab"></div><h3 id="atv-tit">Baixas por dia da semana e hora</h3><div id="atv-heat"></div></section>

<section id="qualidade" class="card"><h2>Qualidade dos dados</h2><div id="qual"></div></section>
"""

JS = r"""
(function(){
var D=window.__DADOS__, H=D.hoje;
function dt(s){var p=s.split('-');return new Date(+p[0],+p[1]-1,+p[2]);}
function addD(s,n){var d=dt(s);d.setDate(d.getDate()+n);return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);}
function dias(a,b){return Math.round((dt(b)-dt(a))/864e5);}
function brl(v){return 'R$ '+(v||0).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2});}
function brl0(v){return 'R$ '+Math.round(v||0).toLocaleString('pt-BR');}
function num(v){return (v||0).toLocaleString('pt-BR');}
function dbr(s){return s?s.slice(8,10)+'/'+s.slice(5,7)+'/'+s.slice(0,4):'—';}
function esc(t){return String(t==null?'':t).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function $(id){return document.getElementById(id);}
var MESES=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
function mesRot(m){return MESES[+m.slice(5,7)-1]+'/'+m.slice(2,4);}

var F={de:null,ate:null,seg:'todos',pessoa:''};
try{var salvo=JSON.parse(localStorage.getItem('filtros-escritorio')||'null');if(salvo){F.seg=salvo.seg||'todos';F.pessoa=salvo.pessoa||'';}}catch(e){}

function preset(p){
 var y=+H.slice(0,4),m=+H.slice(5,7);
 if(p==='mes'){F.de=H.slice(0,8)+'01';F.ate=H;}
 else if(p==='mesant'){var y2=m===1?y-1:y,m2=m===1?12:m-1;F.de=y2+'-'+('0'+m2).slice(-2)+'-01';F.ate=addD(H.slice(0,8)+'01',-1);}
 else if(p==='ano'){F.de=y+'-01-01';F.ate=H;}
 else if(p==='tudo'){F.de=D.inicio;F.ate=H;}
 else{F.de=addD(H,-(+p-1));F.ate=H;}
 $('de').value=F.de;$('ate').value=F.ate;marcarPreset(p);render();
}
function marcarPreset(p){[].forEach.call(document.querySelectorAll('#presets button'),function(b){b.setAttribute('aria-pressed',b.getAttribute('data-p')===p?'true':'false');});}
function noPer(d){return d&&d>=F.de&&d<=F.ate;}
function segOk(r){return F.seg==='todos'||(F.seg==='dig'?r.dig===1||r.dig===true:!(r.dig===1||r.dig===true));}

/* ---- componentes */
function tile(rot,val,sub,cls){return '<div class="tile"><div class="tile-rot">'+esc(rot)+'</div><div class="tile-val">'+val+'</div>'+(sub?'<div class="tile-sub '+(cls||'')+'">'+sub+'</div>':'')+'</div>';}
function barras(itens,fmt,cor,lim){
 fmt=fmt||num;itens=itens.slice(0,lim||14);
 if(!itens.length)return '<p class="vazio">Nada no período.</p>';
 var mx=Math.max.apply(null,itens.map(function(i){return i[1];}))||1;
 return '<div class="hbs">'+itens.map(function(i){var w=Math.max(1,i[1]/mx*100);
  return '<div class="hb" data-tip="'+esc(i[0]+' | '+fmt(i[1])+(i[2]?' | '+i[2]:''))+'"><span class="hb-rot">'+esc(i[0])+'</span><span class="hb-trilho"><span class="hb-barra" style="width:'+w+'%;background:var('+(cor||'--s1')+')"></span></span><span class="hb-val">'+fmt(i[1])+'</span></div>';}).join('')+'</div>';
}
function contar(lista,chave,valor){var m={};lista.forEach(function(r){var ks=chave(r);(Array.isArray(ks)?ks:[ks]).forEach(function(k){m[k]=(m[k]||0)+(valor?valor(r):1);});});
 return Object.keys(m).map(function(k){return [k,m[k]];}).sort(function(a,b){return b[1]-a[1];});}
function tabela(id,cab,linhas,lim){
 lim=lim||400;var mais=linhas.length>lim?'<p class="nota">Mostrando '+lim+' de '+num(linhas.length)+'. Use os filtros ou a busca.</p>':'';
 var h='<input class="busca" type="search" placeholder="Buscar na lista..." aria-label="Buscar na lista" data-alvo="'+id+'-t">'+
  '<div class="tabela-wrap"><table id="'+id+'-t"><thead><tr>'+cab.map(function(c){return '<th'+(c[1]?' class="dir"':'')+'>'+esc(c[0])+'</th>';}).join('')+'</tr></thead><tbody>'+
  linhas.slice(0,lim).map(function(l){return '<tr>'+l.map(function(c,i){return '<td'+(cab[i][1]?' class="dir"':'')+'>'+c+'</td>';}).join('')+'</tr>';}).join('')+
  '</tbody></table></div>'+mais;
 $(id).innerHTML=linhas.length?h:'<p class="vazio">Nada no período.</p>';
}
document.addEventListener('input',function(ev){var b=ev.target;if(!b.classList||!b.classList.contains('busca'))return;var q=b.value.toLowerCase();
 [].forEach.call(document.querySelectorAll('#'+b.getAttribute('data-alvo')+' tbody tr'),function(tr){tr.style.display=tr.textContent.toLowerCase().indexOf(q)>=0?'':'none';});});
function faixa(n){return n<=7?'1 a 7 dias':n<=30?'8 a 30 dias':n<=90?'31 a 90 dias':n<=365?'91 dias a 1 ano':'mais de 1 ano';}
var FAIXAS=['1 a 7 dias','8 a 30 dias','31 a 90 dias','91 dias a 1 ano','mais de 1 ano'];
function porFaixa(lista,diasF,valor){var m={};FAIXAS.forEach(function(f){m[f]=0;});lista.forEach(function(r){m[faixa(diasF(r))]+=valor?valor(r):1;});return FAIXAS.map(function(f){return [f,m[f]];});}

/* ---- pessoas no seletor */
(function(){var s={};
 D.protocolos.forEach(function(r){s[r.adv]=1;s[r.quem]=1;});D.atrasadas.forEach(function(r){r.pessoas.forEach(function(p){s[p]=1;});});
 D.fin.forEach(function(r){if(r.adv)s[r.adv]=1;});D.atividade.forEach(function(r){s[r[2]]=1;});(D.acessos||[]).forEach(function(r){s[r[1]]=1;});
 delete s['Sem processo'];delete s['Sem responsável'];
 var sel=$('pessoa');Object.keys(s).sort(function(a,b){return a.localeCompare(b,'pt');}).forEach(function(n){var o=document.createElement('option');o.value=n;o.textContent=n;sel.appendChild(o);});
 sel.value=F.pessoa;if(sel.value!==F.pessoa)F.pessoa='';
})();

function render(){
 try{localStorage.setItem('filtros-escritorio',JSON.stringify({seg:F.seg,pessoa:F.pessoa}));}catch(e){}
 [].forEach.call(document.querySelectorAll('#segmento button'),function(b){b.setAttribute('aria-pressed',b.getAttribute('data-s')===F.seg?'true':'false');});
 var P=F.pessoa, nd=dias(F.de,F.ate)+1;
 $('periodo-txt').textContent=dbr(F.de)+' a '+dbr(F.ate)+' ('+nd+' dias)'+(P?' · '+P:'');

 /* iniciais */
 var ini=D.protocolos.filter(function(r){return noPer(r.d)&&segOk(r)&&(!P||r.adv===P||r.quem===P);});
 var iniDig=ini.filter(function(r){return r.dig;}).length;
 $('t-ini').innerHTML=tile('Protocoladas',num(ini.length))+tile('Escritório',num(ini.length-iniDig))+tile('Digital caminhoneiro',num(iniDig))+
  tile('Média por semana',(ini.length/Math.max(1,nd/7)).toLocaleString('pt-BR',{maximumFractionDigits:1}));
 $('ini-adv').innerHTML=barras(contar(ini,function(r){return r.adv;}));
 $('ini-tipo').innerHTML=barras(contar(ini,function(r){return r.tipo||'Sem tipo';}),num,'--s1',12);
 $('ini-quem').innerHTML=barras(contar(ini,function(r){return r.quem;}),num,'--s2');
 var im=contar(ini,function(r){return r.d.slice(0,7);}).sort(function(a,b){return a[0]<b[0]?-1:1;}).map(function(x){return [mesRot(x[0]),x[1]];});
 $('ini-mes').innerHTML=barras(im,num,'--s1',24);
 tabela('ini-lista',[['Data'],['Cliente'],['Processo'],['Tipo de ação'],['Advogado'],['Quem protocolou'],['Negócio']],
  ini.slice().sort(function(a,b){return a.d<b.d?1:-1;}).map(function(r){return [dbr(r.d),esc(r.cli),esc(r.proc),esc(r.tipo),esc(r.adv),esc(r.quem),r.dig?'Digital':'Escritório'];}));

 /* atrasadas */
 var atrP=$('atr-periodo').checked;
 var fP=$('atr-f-pessoa').value,fA=$('atr-f-adv').value,fT=$('atr-f-tipo').value;
 var atr=D.atrasadas.filter(function(r){return segOk(r)&&(!atrP||noPer(r.d))&&(!P||r.pessoas.indexOf(P)>=0)&&
  (!fP||r.pessoas.indexOf(fP)>=0)&&(!fA||r.adv===fA)&&(!fT||r.tipo===fT);});
 atr.forEach(function(r){r.dias=dias(r.d,H);});
 var atr30=atr.filter(function(r){return r.dias>30;}).length, atrF=atr.filter(function(r){return r.fatal;}).length;
 $('t-atr').innerHTML=tile('Atrasadas',num(atr.length))+tile('Com mais de 30 dias',num(atr30),'',atr30?'ruim':'')+
  tile('Com prazo fatal lançado',num(atrF))+tile('Urgentes',num(atr.filter(function(r){return r.urg;}).length));
 $('atr-pessoa').innerHTML=barras(contar(atr,function(r){return P?[P]:fP?[fP]:r.pessoas;}),num,'--s8',20);
 $('atr-faixa').innerHTML=barras(porFaixa(atr,function(r){return r.dias;}),num,'--s8');
 tabela('atr-lista',[['Atraso',1],['Data'],['Tipo'],['Cliente'],['Processo'],['Pessoa(s)'],['Advogado do processo']],
  atr.slice().sort(function(a,b){return (b.urg-a.urg)||(b.dias-a.dias);}).map(function(r){
   return ['<b>'+r.dias+' d</b>'+(r.urg?' <span class="pill ruim">urgente</span>':''),dbr(r.d)+(r.fatal?' <span class="pill">prazo</span>':''),esc(r.tipo),esc(r.cli),esc(r.proc),esc(r.pessoas.join(', ')),esc(r.adv)];}));

 /* inadimplencia */
 var inaP=$('ina-periodo').checked;
 var ina=D.fin.filter(function(r){return r.e==='r'&&!r.p&&r.v&&r.v<H&&segOk(r)&&(!inaP||noPer(r.v))&&(!P||r.adv===P);});
 ina.forEach(function(r){r.dias=dias(r.v,H);});
 var inaT=ina.reduce(function(s,r){return s+r.val;},0), cl={};ina.forEach(function(r){cl[r.cli]=1;});
 var ina90=ina.filter(function(r){return r.dias>90;}).reduce(function(s,r){return s+r.val;},0);
 $('t-ina').innerHTML=tile('Em atraso',brl0(inaT),num(ina.length)+' parcelas')+tile('Clientes',num(Object.keys(cl).length))+
  tile('Atraso acima de 90 dias',brl0(ina90),inaT?Math.round(ina90/inaT*100)+'% do total':'',ina90?'ruim':'');
 var porAdv={};ina.forEach(function(r){var a=porAdv[r.adv]=porAdv[r.adv]||{v:0,n:0,c:{}};a.v+=r.val;a.n++;a.c[r.cli]=1;});
 $('ina-adv').innerHTML=barras(Object.keys(porAdv).map(function(k){var a=porAdv[k];return [k,a.v,a.n+' parcelas · '+Object.keys(a.c).length+' clientes'];}).sort(function(a,b){return b[1]-a[1];}),brl0,'--s8',20);
 $('ina-faixa').innerHTML=barras(porFaixa(ina,function(r){return r.dias;},function(r){return r.val;}),brl0,'--s8');
 tabela('ina-lista',[['Vencimento'],['Atraso',1],['Cliente'],['Advogado'],['Categoria'],['Valor',1],['Processo'],['Descrição']],
  ina.slice().sort(function(a,b){return b.dias-a.dias;}).map(function(r){return [dbr(r.v),r.dias+' d',esc(r.cli),esc(r.adv),esc(r.cat),brl(r.val),esc(r.proc),'<small>'+esc(r.desc)+'</small>'];}));

 /* financeiro */
 var pagos=D.fin.filter(function(r){return r.p&&noPer(r.p)&&segOk(r)&&(!P||r.adv===P);});
 var ent=pagos.filter(function(r){return r.e==='r';}), sai=pagos.filter(function(r){return r.e==='d';});
 var sE=ent.reduce(function(s,r){return s+r.val;},0), sS=sai.reduce(function(s,r){return s+r.val;},0);
 var hon=ent.filter(function(r){return r.hon;}), sH=hon.reduce(function(s,r){return s+r.val;},0);
 $('t-fin').innerHTML=tile('Entradas',brl0(sE))+tile('dos quais honorários',brl0(sH),sE?Math.round(sH/sE*100)+'% das entradas':'')+
  tile('Saídas',brl0(sS))+tile('Resultado',brl0(sE-sS),'',sE-sS<0?'ruim':'bom');
 var meses={};pagos.forEach(function(r){var m=meses[r.p.slice(0,7)]=meses[r.p.slice(0,7)]||{e:0,s:0,h:0};if(r.e==='r'){m.e+=r.val;if(r.hon)m.h+=r.val;}else m.s+=r.val;});
 var mk=Object.keys(meses).sort(), mx=Math.max.apply(null,mk.map(function(k){return Math.max(meses[k].e,meses[k].s);}).concat([1]));
 function mb(v){return '<span class="mini-bar" style="width:'+Math.max(1,v/mx*120)+'px"></span>'+brl0(v);}
 $('fin-mes').innerHTML=mk.length?'<div class="tabela-wrap"><table><thead><tr><th>Mês</th><th>Entradas</th><th class="dir">Honorários</th><th>Saídas</th><th class="dir">Resultado</th></tr></thead><tbody>'+
  mk.map(function(k){var m=meses[k],r=m.e-m.s;return '<tr><td>'+mesRot(k)+'</td><td>'+mb(m.e)+'</td><td class="dir">'+brl0(m.h)+'</td><td>'+mb(m.s)+'</td><td class="dir '+(r<0?'neg':'pos')+'">'+brl0(r)+'</td></tr>';}).join('')+'</tbody></table></div>':'<p class="vazio">Nada pago no período.</p>';
 $('fin-adv').innerHTML=barras(contar(hon,function(r){return r.adv||'Sem advogado';},function(r){return r.val;}),brl0,'--s1',20);
 $('fin-ent').innerHTML=barras(contar(ent,function(r){return r.cat;},function(r){return r.val;}),brl0,'--s1',15);
 $('fin-sai').innerHTML=P?'<p class="vazio">Saídas não são lançadas por advogado: limpe o filtro de pessoa para ver.</p>':
  barras(contar(sai,function(r){return r.cat;},function(r){return r.val;}),brl0,'--s2',15)+(F.seg==='dig'?'<p class="nota">As saídas do digital (tráfego, vendedora) não têm marcação própria no ADVBOX: só aparecem aqui se o lançamento estiver ligado a processo do digital.</p>':'');
 var aRec=D.fin.filter(function(r){return r.e==='r'&&!r.p&&r.v>=H&&segOk(r)&&(!P||r.adv===P);});
 function ateD(n){var lim=addD(H,n);return aRec.filter(function(r){return r.v<=lim;}).reduce(function(s,r){return s+r.val;},0);}
 $('fin-receber').innerHTML=barras([['Próximos 30 dias',ateD(30)],['Próximos 60 dias',ateD(60)],['Próximos 90 dias',ateD(90)],['Tudo a vencer',ateD(36500)]],brl0,'--s3');

 /* carteira */
 var cart=D.carteira.filter(function(r){return segOk({dig:r[1]})&&(!P||r[0]===P);});
 $('cart').innerHTML=barras(contar(cart,function(r){return r[0];}),num,'--s2',25);

 /* atividade */
 var atv=D.atividade.filter(function(r){return noPer(r[0])&&segOk({dig:r[3]})&&(!P||r[2]===P);});
 var pp={};atv.forEach(function(r){var p=pp[r[2]]=pp[r[2]]||{n:0,d:{}};p.n++;var x=p.d[r[0]]=p.d[r[0]]||[24,-1];x[0]=Math.min(x[0],r[1]);x[1]=Math.max(x[1],r[1]);});
 function med(a){a=a.slice().sort(function(x,y){return x-y;});return a.length?a[Math.floor(a.length/2)]:null;}
 var lin=Object.keys(pp).map(function(k){var p=pp[k],ds=Object.keys(p.d);return [k,ds.length,p.n,med(ds.map(function(d){return p.d[d][0];})),med(ds.map(function(d){return p.d[d][1];})),ds.sort().pop()];}).sort(function(a,b){return b[2]-a[2];});
 tabela('atv-tab',[['Pessoa'],['Dias com baixa',1],['Baixas',1],['1ª baixa (típica)',1],['Última baixa (típica)',1],['Último dia']],
  lin.map(function(l){return [esc(l[0]),num(l[1]),num(l[2]),l[3]==null?'—':l[3]+'h',l[4]==null?'—':l[4]+'h',dbr(l[5])];}));
 var hm={},hmx=1;atv.forEach(function(r){var w=(dt(r[0]).getDay()+6)%7,k=w+'-'+r[1];hm[k]=(hm[k]||0)+1;if(hm[k]>hmx)hmx=hm[k];});
 var SEM=['seg','ter','qua','qui','sex','sáb','dom'],g='<div class="heat" role="table" aria-label="Baixas por dia e hora"><div class="h"></div>';
 for(var h=6;h<=22;h++)g+='<div class="h">'+h+'h</div>';
 SEM.forEach(function(s,w){g+='<div class="h" style="justify-content:flex-start">'+s+'</div>';for(var h=6;h<=22;h++){var v=hm[w+'-'+h]||0;
  g+='<div class="'+(v?'c':'')+'" style="'+(v?'opacity:'+(0.15+0.85*v/hmx).toFixed(2):'background:var(--grid)')+'" data-tip="'+s+' '+h+'h | '+v+' baixa(s)"></div>';}});
 $('atv-heat').innerHTML=atv.length?g+'</div>':'<p class="vazio">Nada no período.</p>';
 $('atv-tit').textContent='Baixas por dia da semana e hora'+(P?' · '+P:' · todos');

 /* acessos (login) */
 var acs=D.acessos.filter(function(r){return noPer(r[0])&&(!P||r[1]===P);});
 $('acs-aviso').innerHTML=D.acessos_aviso?'<div class="aviso">'+esc(D.acessos_aviso)+'</div>':'';
 var uteis=0;for(var dd=F.de;dd<=F.ate&&dd<=H;dd=addD(dd,1)){var wd=dt(dd).getDay();if(wd>0&&wd<6)uteis++;}
 function hm2m(s){var p=(s||'').split(':');return p.length<2?null:(+p[0])*60+(+p[1]);}
 function m2hm(m){return m==null?'—':('0'+Math.floor(m/60)).slice(-2)+':'+('0'+(m%60)).slice(-2);}
 function medN(a){a=a.filter(function(x){return x!=null;}).sort(function(x,y){return x-y;});return a.length?a[Math.floor(a.length/2)]:null;}
 var pa={};acs.forEach(function(r){var p=pa[r[1]]=pa[r[1]]||{d:{},ini:[],fim:[],fora:0,ult:''};
  var wd=dt(r[0]).getDay();if(wd>0&&wd<6)p.d[r[0]]=1;p.ini.push(hm2m(r[3]));p.fim.push(hm2m(r[4]));if(!r[5])p.fora++;if(r[0]>p.ult)p.ult=r[0];});
 var la=Object.keys(pa).map(function(k){var p=pa[k],du=Object.keys(p.d).length;return [k,du,Math.max(0,uteis-du),medN(p.ini),medN(p.fim),p.fora,p.ult];})
  .sort(function(a,b){return b[2]-a[2]||a[0].localeCompare(b[0],'pt');});
 var semNada=la.filter(function(l){return l[6]<addD(H,-6);}).length;
 $('t-acs').innerHTML=tile('Dias úteis no período',num(uteis))+tile('Pessoas que entraram',num(la.length))+
  tile('Acessos fora do escritório',num(acs.filter(function(r){return !r[5];}).length),'dias-pessoa')+
  tile('Sem entrar há 7+ dias',num(semNada),'',semNada?'ruim':'');
 tabela('acs-tab',[['Pessoa'],['Dias úteis com acesso',1],['Dias úteis sem acesso',1],['1º login (típico)',1],['Último login (típico)',1],['Dias fora do escritório',1],['Último acesso']],
  la.map(function(l){return [esc(l[0]),num(l[1]),l[2]?'<b>'+num(l[2])+'</b>':'0',m2hm(l[3]),m2hm(l[4]),num(l[5]),dbr(l[6])];}));
 tabela('acs-lista',[['Data'],['Dia'],['Pessoa'],['1º login',1],['Último login',1],['IP'],['Onde']],
  acs.slice().sort(function(a,b){return a[0]<b[0]?1:a[0]>b[0]?-1:a[1].localeCompare(b[1],'pt');}).map(function(r){
   return [dbr(r[0]),['dom','seg','ter','qua','qui','sex','sáb'][dt(r[0]).getDay()],esc(r[1]),esc(r[3]),esc(r[4]),esc(r[2]),r[5]?'Escritório':'<span class="pill">fora</span>'];}),300);

 /* resumo */
 $('t-resumo').innerHTML=tile('Iniciais protocoladas',num(ini.length),iniDig+' do digital')+
  tile('Tarefas atrasadas',num(atr.length),atr30+' com mais de 30 dias',atr30?'ruim':'')+
  tile('Honorários em atraso',brl0(inaT),num(Object.keys(cl).length)+' clientes',inaT?'ruim':'')+
  tile('Honorários recebidos',brl0(sH))+tile('Entradas',brl0(sE))+tile('Saídas',P?'—':brl0(sS),P?'filtro de pessoa':'')+
  tile('Resultado',P?'—':brl0(sE-sS),'',P?'':(sE-sS<0?'ruim':'bom'));
 $('nota-seg').textContent=F.seg==='dig'?'Mostrando só o digital caminhoneiro (origem DIG TRAB - CAMINHONEIRO no cliente, tipo de ação DIG TRAB ou categoria HONORÁRIOS DIGITAL).':
  F.seg==='off'?'Mostrando só o escritório (tudo que não é digital caminhoneiro).':'';
}

/* qualidade (fixo) */
(function(){var q=D.qualidade;
 $('qual').innerHTML='<ul class="analise">'+
 '<li class="neutro"><span>·</span><div>'+num(q.digitais)+' processos reconhecidos como digital caminhoneiro (origem DIG TRAB - CAMINHONEIRO ou tipo de ação DIG TRAB). A origem só importa para essa separação.</div></li>'+
 (q.suspeitos.length?'<li class="ruim"><span>!</span><div><b>'+q.suspeitos.length+'</b> processo(s) com origem do digital caminhoneiro que não é trabalhista (cadastro provavelmente errado, conta como digital): '+
  q.suspeitos.map(function(s){return esc(s.cli)+' · '+esc(s.tipo)+' · '+esc(s.adv)+(s.proc?' · '+esc(s.proc):'');}).join('; ')+'</div></li>':
  '<li class="bom"><span>✓</span><div>Nenhum caso fora do trabalhista com origem do digital.</div></li>')+
 '<li class="neutro"><span>·</span><div>O "responsável" do lançamento financeiro é sempre quem lançou (Rita). Por isso o advogado do honorário sai do centro de custo ou do processo vinculado.</div></li>'+
 '<li class="neutro"><span>·</span><div>Despesas do digital (tráfego, vendedora) não têm centro de custo próprio: sugestão, criar o centro "DIGITAL".</div></li></ul>';
})();

[].forEach.call(document.querySelectorAll('#presets button'),function(b){b.addEventListener('click',function(){preset(b.getAttribute('data-p'));});});
[].forEach.call(document.querySelectorAll('#segmento button'),function(b){b.addEventListener('click',function(){F.seg=b.getAttribute('data-s');render();});});
$('pessoa').addEventListener('change',function(){F.pessoa=this.value;render();});
['de','ate'].forEach(function(id){$(id).addEventListener('change',function(){var a=$('de').value,b=$('ate').value;if(a&&b&&a<=b){F.de=a;F.ate=b;marcarPreset('');render();}});});
(function(){function opc(id,vals){var sel=$(id),u={};vals.forEach(function(v){if(v)u[v]=1;});
 Object.keys(u).sort(function(a,b){return a.localeCompare(b,'pt');}).forEach(function(v){var o=document.createElement('option');o.value=v;o.textContent=v;sel.appendChild(o);});
 sel.addEventListener('change',render);}
 var ps=[];D.atrasadas.forEach(function(r){ps=ps.concat(r.pessoas);});
 opc('atr-f-pessoa',ps);opc('atr-f-adv',D.atrasadas.map(function(r){return r.adv;}));opc('atr-f-tipo',D.atrasadas.map(function(r){return r.tipo;}));})();
$('atr-periodo').addEventListener('change',render);$('ina-periodo').addEventListener('change',render);
$('de').min=$('ate').min=D.inicio;$('de').max=$('ate').max=H;
preset('mes');
})();
"""

MENU = (('resumo', 'Resumo'), ('iniciais', 'Iniciais protocoladas'), ('atrasadas', 'Tarefas atrasadas'),
        ('inadimplencia', 'Honorários em atraso'), ('financeiro', 'Financeiro'), ('carteira', 'Carteira ativa'),
        ('acessos', 'Acessos (login)'), ('atividade', 'Atividade no ADVBOX'), ('qualidade', 'Qualidade dos dados'))


def montar(dados):
    pag = painel_html.PAGINA
    pag = pag.replace(pag[pag.index('<style>') + 7:pag.index('</style>')], _css() + EXTRA_CSS)
    gerado = dados['gerado_em'].replace('T', ' ')[:16]
    menu = ''.join(f'<a href="#{i}" data-sec="{i}">{r}</a>' for i, r in MENU)
    blob = json.dumps(dados, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    corpo = CORPO + f'<script>window.__DADOS__={blob};</script><script>{JS}</script>'
    return (pag.replace('<title>Painel de Gestão K&amp;F</title>', '<title>Painel do Escritório K&amp;F</title>')
            .replace('{{TITULO}}', 'Painel do Escritório')
            .replace('{{GERADO}}', f'{painel_html.dbr(gerado[:10], True)} às {gerado[11:]}')
            .replace('{{LOGO}}', painel_html._logo())
            .replace('{{MENU}}', menu)
            .replace('{{EXEMPLO}}', '<div class="aviso">Dados FICTÍCIOS (--exemplo)</div>' if dados.get('exemplo') else '')
            .replace('{{CORPO}}', corpo))
