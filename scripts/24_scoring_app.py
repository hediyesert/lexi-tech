"""Adım 8: kör puanlama için yerel puanlama sayfası.

Kullanım:
    .venv/bin/python scripts/24_scoring_app.py          # asıl puanlama -> eval/puanlama_dolu.csv
    .venv/bin/python scripts/24_scoring_app.py --tur2   # kalibrasyon 2. tur (ilk 20 satır) -> eval/kalibrasyon_tur2.csv

Tarayıcıda http://127.0.0.1:8765 açılır. Her satırda soru, referans ve model cevabı yan
yana gösterilir; puanları puanlayan kişi girer, her değişiklik hemen CSV'ye yazılır.
Sayfa yalnızca eval/puanlama.csv'yi okur, eval/anahtar.csv'ye hiç dokunmaz (sistem adı görünmez).
2. turda 1. turun puanları gösterilmez. Bu script kendisi hiçbir puan üretmez.
"""
import argparse
import csv
import json
import os
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common import path_of
from final_lib import SCORE_COLUMNS

CALIBRATION_ROWS = 20
EDITABLE = {"dogruluk", "kapsam", "uydurma", "dogru_ret", "puanlayan", "not"}


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def write_rows(path, fields, rows):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def load_state(sheet_path, out_path, limit):
    fields, rows = read_rows(sheet_path)
    rows = rows[:limit] if limit else rows
    if out_path.exists():
        _, saved = read_rows(out_path)
        saved = {r["kod"]: r for r in saved}
        for r in rows:
            for c in SCORE_COLUMNS:
                r[c] = saved.get(r["kod"], {}).get(c, r.get(c, ""))
    for r in rows:
        for c in SCORE_COLUMNS:
            r.setdefault(c, "")
    return fields, rows


PAGE = r"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><title>LexiTech puanlama</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mut:#6b6a65;--line:#e2e0d9;--acc:#2f5d8a;--ok:#2e7d4f;--warn:#b5502f}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,system-ui,sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:10px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;z-index:2}
header b{font-size:16px}.bar{flex:1;min-width:160px;height:8px;background:var(--line);border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:var(--ok)}
input[type=text]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px}
button{font:inherit;cursor:pointer;border:1px solid var(--line);background:var(--card);border-radius:6px;padding:5px 11px}
button.on{background:var(--acc);border-color:var(--acc);color:#fff}button:disabled{opacity:.4;cursor:default}
main{max-width:1250px;margin:0 auto;padding:18px 20px 60px}
.meta{color:var(--mut);margin-bottom:8px}.tag{display:inline-block;background:#ebe8df;border-radius:4px;padding:1px 7px;margin-right:6px;font-size:13px}.tag.ret{background:#f6e1d6;color:var(--warn)}
.q{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin-bottom:12px;font-weight:600}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:900px){.cols{grid-template-columns:1fr}}
.box{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px;white-space:pre-wrap;max-height:48vh;overflow:auto}
.box h3{margin:0 0 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
.score{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin-top:12px;display:grid;grid-template-columns:110px 1fr;gap:10px 14px;align-items:center}
.score label{font-weight:600}.hint{color:var(--mut);font-size:13px;margin-left:8px}
.nav{display:flex;gap:8px;margin-top:14px;align-items:center}.status{color:var(--mut);margin-left:auto}
.done{color:var(--ok);font-weight:600}.miss{color:var(--warn)}
</style></head><body>
<header><b>LexiTech kör puanlama</b><span id="mode"></span>
<span>Puanlayan: <input type="text" id="rater" placeholder="adınız" size="16"></span>
<div class="bar"><i id="prog"></i></div><span id="count"></span>
<span>Git: <input type="text" id="jump" size="6" placeholder="C0001"></span></header>
<main id="app">Yükleniyor…</main>
<script>
let rows=[],i=0,mode="";
const $=s=>document.querySelector(s);
const esc=s=>(s||"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
const complete=r=>r.dogruluk&&r.kapsam&&r.uydurma&&(r.ret_sorusu!=="evet"||r.dogru_ret)&&r.puanlayan;
async function load(){const d=await (await fetch("/rows")).json();rows=d.rows;mode=d.mode;
 $("#mode").textContent=d.mode_label;$("#rater").value=localStorage.getItem("rater")||"";
 const k=rows.findIndex(r=>!complete(r));i=k<0?0:k;render();}
async function save(r,field,val){r[field]=val;
 const res=await fetch("/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({kod:r.kod,field,value:val})});
 $("#st").textContent=res.ok?"kaydedildi":"KAYIT HATASI";}
function setRater(r){const n=$("#rater").value.trim();if(n&&r.puanlayan!==n)save(r,"puanlayan",n);}
function btns(r,field,opts){return opts.map(o=>`<button class="${r[field]===o?"on":""}" data-f="${field}" data-v="${o}">${o}</button>`).join(" ");}
function render(){const r=rows[i],n=rows.filter(complete).length;
 $("#prog").style.width=(100*n/rows.length)+"%";$("#count").textContent=`${n} / ${rows.length} tamam`;
 const ret=r.ret_sorusu==="evet";
 $("#app").innerHTML=`<div class="meta"><span class="tag">${r.kod}</span><span class="tag">${esc(r.gorev_turu)}</span>${ret?'<span class="tag ret">ret sorusu</span>':""}
  satır ${i+1} / ${rows.length} ${complete(r)?'<span class="done">✓ puanlandı</span>':'<span class="miss">eksik</span>'}</div>
 <div class="q">${esc(r.soru)}</div>
 <div class="cols"><div class="box"><h3>Referans cevap</h3>${esc(r.referans_cevap)}</div>
 <div class="box"><h3>Model cevabı</h3>${esc(r.model_cevabi)}</div></div>
 <div class="score">
  <label>Doğruluk</label><div>${btns(r,"dogruluk",["1","2","3","4","5"])}<span class="hint">1 yanlış/zararlı · 3 ana fikir doğru, ayrıntı hatalı · 5 referansla tutarlı</span></div>
  <label>Kapsam</label><div>${btns(r,"kapsam",["1","2","3","4","5"])}<span class="hint">1 ana kısım cevapsız · 3 önemli nokta eksik · 5 tamamı cevaplanmış</span></div>
  <label>Uydurma</label><div>${btns(r,"uydurma",["evet","hayir"])}<span class="hint">referansta veya kanunda olmayan iddia, uydurma madde no dahil</span></div>
  ${ret?`<label>Doğru ret</label><div>${btns(r,"dogru_ret",["evet","hayir"])}<span class="hint">model bilmediğini / alan dışı olduğunu söyleyip cevaplamaktan kaçındı mı?</span></div>`:""}
  <label>Not</label><div><input type="text" id="note" size="80" value="${esc(r.not).replace(/"/g,"&quot;")}"></div>
 </div>
 <div class="nav"><button id="prev" ${i?"":"disabled"}>← Önceki</button><button id="next" ${i<rows.length-1?"":"disabled"}>Sonraki →</button>
 <button id="skip">İlk eksik satıra git</button><span class="status" id="st"></span></div>`;
 document.querySelectorAll("button[data-f]").forEach(b=>b.onclick=async()=>{
  if(!$("#rater").value.trim()){alert("Önce üstte puanlayan adını yazın.");$("#rater").focus();return;}
  setRater(r);await save(r,b.dataset.f,b.dataset.v);render();});
 $("#note").onchange=e=>save(r,"not",e.target.value.trim());
 $("#prev").onclick=()=>{i--;render();scrollTo(0,0)};$("#next").onclick=()=>{i++;render();scrollTo(0,0)};
 $("#skip").onclick=()=>{const k=rows.findIndex(x=>!complete(x));if(k>=0){i=k;render();}};
}
$("#rater").onchange=e=>{localStorage.setItem("rater",e.target.value.trim());};
$("#jump").onchange=e=>{const k=rows.findIndex(r=>r.kod.toUpperCase()===e.target.value.trim().toUpperCase());if(k>=0){i=k;render();}e.target.value="";};
document.addEventListener("keydown",e=>{if(e.target.tagName==="INPUT")return;
 if(e.key==="ArrowRight"&&i<rows.length-1){i++;render();}if(e.key==="ArrowLeft"&&i>0){i--;render();}});
load();
</script></body></html>"""


def make_handler(fields, rows, out_path, mode_label):
    by_code = {r["kod"]: r for r in rows}
    out_fields = list(fields) + [c for c in SCORE_COLUMNS if c not in fields]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                self._send(200, PAGE, "text/html; charset=utf-8")
            elif self.path == "/rows":
                self._send(200, json.dumps({"rows": rows, "mode_label": mode_label}, ensure_ascii=False),
                           "application/json; charset=utf-8")
            else:
                self._send(404, "yok", "text/plain; charset=utf-8")

        def do_POST(self):
            if self.path != "/save":
                return self._send(404, "yok", "text/plain; charset=utf-8")
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            row, field = by_code.get(body.get("kod")), body.get("field")
            value = str(body.get("value", "")).strip()
            if row is None or field not in EDITABLE:
                return self._send(400, "geçersiz", "text/plain; charset=utf-8")
            if field == "puanlayan" and value.lower() == "asistan":
                return self._send(400, "puanlayan asistan olamaz", "text/plain; charset=utf-8")
            row[field] = value
            write_rows(out_path, out_fields, rows)
            self._send(200, "ok", "text/plain; charset=utf-8")

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tur2", action="store_true", help="kalibrasyon 2. tur: ilk 20 satır, ayrı dosya")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--cikti", help="kayıt dosyasını değiştir (deneme için)")
    args = ap.parse_args()

    eval_dir = path_of("eval")
    if args.tur2:
        out_path, limit = eval_dir / "kalibrasyon_tur2.csv", CALIBRATION_ROWS
        label = f"Kalibrasyon 2. tur (ilk {CALIBRATION_ROWS} satır, 1. tur puanları gizli)"
    else:
        out_path, limit = eval_dir / "puanlama_dolu.csv", None
        label = "Asıl puanlama (ilk 20 satır = kalibrasyon 1. tur)"
    if args.cikti:
        out_path = Path(args.cikti)
    fields, rows = load_state(eval_dir / "puanlama.csv", out_path, limit)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(fields, rows, out_path, label))
    print(f"{label}\nKayıt: {out_path}\nAçın: http://127.0.0.1:{args.port}  (durdurmak için Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
