from summary import *
O=Path('../../outputs')
O.mkdir(exist_ok=True,parents=True)
S=table()
assert len(S)==20
def row(n,c=248,g='adaptive'):return next(r for r in S if r['model']==n and r['cutoff']==c and r['gate']==g)
def code(n):return 'V6 · 7' if n=='v6s' else n.upper()
def tab(c=248):
 h='<div class="scroll"><table><thead><tr><th>Réglage</th><th>Cibles<br>/384</th><th>Erreurs<br>/384</th><th>Erreurs en<br>1 h 57</th><th>Calme<br>/4</th><th>Robinet<br>/2</th><th>Pic Henri<br>/256</th></tr></thead><tbody>'
 for n in ['v5']+models:
  g='fixed' if n=='v5' and '<td>' not in h else 'adaptive'
  r=row(n,c,g)
  label=code(n)+(' · fixe' if g=='fixed' else '')
  h+='<tr><td>'+label+'</td>'+''.join('<td>'+str(r[k]).replace('.0','').replace('.',',')+'</td>' for k in ('TP','FP','continuousFP','quiet','tap','Henri'))+'</tr>'
 return h+'</tbody></table></div>'
def curve(n):
 f=list(csv.DictReader(open(n+'-stream.csv')))
 return ' '.join(f"{65+float(r['block'])*.45:.1f},{274-float(r['mean'])*.8:.1f}" for r in f if r['session']=='4')
def graph():
 h='<svg viewBox="0 0 960 320" role="img" aria-label="Score de la carte V5 et simulations du rejeu au robinet">'
 for a,b,w in [(131,374,'Coucou Colombe'),(375,620,'Denise'),(1326,1569,'Coca-Cola'),(1570,1818,'Henri')]:
  h+=f'<rect x="{65+.45*a}" y="48" width="{.45*(b-a)}" height="226" fill="#eaf3f3"/><text x="{65+.225*(a+b)}" y="34" text-anchor="middle" font-size="13">{w}</text>'
 for s in [0,64,128,192,248]:
  y=274-.8*s
  h+=f'<path d="M65 {y}h864" stroke="{("#ce5629" if s==248 else "#bdd2d5")}" stroke-dasharray="4,4"/><text x="54" y="{y+4}" text-anchor="end">{s}</text>'
 for i in [0,4,8,12,16,19.2]:
  h+=f'<text x="{65+45*i}" y="300" text-anchor="middle">{str(i).replace(".",",")} s</text>'
 for n in ['board','v5','v6','v7','v8']:
  h+=f'<polyline id="p{n}" style="display:{("inline" if n in ["board","v8"] else "none")}" points="{curve(n)}" fill="none" stroke="{("#183958" if n=="board" else "#008a75")}" stroke-width="2.4"/>'
 return h+'</svg>'
def levels():
 h='<div class="scroll"><table><thead><tr><th>Voix / bruit</th><th>−4 dB</th><th>0 dB</th><th>+4 dB</th><th>+8 dB</th></tr></thead>'
 for n in ['v5','v6','v7','v8']:
  h+='<tr><td>'+code(n)+'</td>'+''.join('<td>'+str(row(n)['snr'+str(i)])+'</td>' for i in (-4,0,4,8))+'</tr>'
 return h+'</table></div>'
def metrics():
 h='<div class="scroll"><table><thead><tr><th>Modèle</th><th>Détectés /223</th><th>Erreurs /798</th><th>FLEURS /676</th><th>Henri · trois phases</th></tr></thead>'
 for n in models:
  r=row(n); phases=' · '.join(str(replay(n,248,4,p)['peaks'][3]).replace('.',',') for p in (0,1,2))
  h+='<tr><td>'+code(n)+'</td>'+''.join('<td>'+str(r[k])+'</td>' for k in ('originalTP','originalFP','dryFR'))+'<td>'+phases+'</td></tr>'
 return h+'</table></div>'
t=Path('report.html').read_text(encoding='utf-8')
for a,b in [('GRAPH',graph()),('R248',tab()),('R252',tab(252)),('LEVELS',levels()),('OTHER',metrics())]:t=t.replace('@@'+a+'@@',b)
assert '@@' not in t
(O/'Colombe-MICplus-rapport.html').write_text(t,encoding='utf-8')
