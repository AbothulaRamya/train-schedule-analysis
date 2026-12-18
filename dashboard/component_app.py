from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "Dataset1.csv"
CLEAN = ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
ASSETS = ROOT / "assets" / "images"


@st.cache_data(show_spinner="Loading Dataset1.csv")
def load_frame() -> pd.DataFrame:
    path = CLEAN if CLEAN.exists() else RAW
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    frame = pd.read_csv(path)
    frame["Arrival_time"] = frame["Arrival_time"].astype("string")
    frame["Departure_Time"] = frame["Departure_Time"].astype("string")
    return frame


def seconds_clock(value: object) -> int | None:
    text = "" if pd.isna(value) else str(value).strip()
    try:
        h, m, s = map(int, text.split(":"))
        return h * 3600 + m * 60 + s
    except (ValueError, AttributeError):
        return None


def journey_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (train, route), group in frame.groupby(["Train_No", "Route_Number"] if "Route_Number" in frame else ["Train_No"], sort=False):
        key = group["SN"] if "SN" in group else group.index
        ordered = group.assign(_sn=key).sort_values("_sn", kind="stable")
        first = ordered.iloc[0]
        last = ordered.iloc[-1]
        start = seconds_clock(first.get("Departure_Time"))
        end = seconds_clock(last.get("Arrival_time"))
        hours = None
        if start is not None and end is not None:
            duration = end - start
            if duration < 0:
                duration += 86400
            hours = duration / 3600
        category = "Short" if hours is not None and hours <= 4 else "Medium" if hours is not None and hours <= 12 else "Long" if hours is not None else None
        rows.append({"Train_No": train, "Duration_Hours": hours, "Duration_Category": category})
    return pd.DataFrame(rows)


def main() -> None:
    st.set_page_config(page_title="TrainAnalytics", page_icon="🚆", layout="wide", initial_sidebar_state="collapsed")
    try:
        frame = load_frame()
    except Exception as exc:
        st.error(str(exc))
        st.stop()

    journeys = journey_metrics(frame)
    valid = journeys["Duration_Hours"].dropna()
    avg_minutes = round(valid.mean() * 60) if not valid.empty else 0
    avg_text = f"{avg_minutes // 60}h {avg_minutes % 60:02d}m"

    station_frequency = (
        frame.groupby(["Station_Name", "Station_Code"], as_index=False)["Train_No"]
        .nunique()
        .rename(columns={"Train_No": "count"})
        .sort_values(["count", "Station_Name"], ascending=[False, True])
        .head(5)
    )
    top_stations = [{"name": str(r.Station_Name), "count": int(r.count)} for r in station_frequency.itertuples(index=False)]

    categories = journeys["Duration_Category"].value_counts(dropna=True).reindex(["Short", "Medium", "Long"], fill_value=0)
    avg_by_category = journeys.dropna(subset=["Duration_Hours", "Duration_Category"]).groupby("Duration_Category")["Duration_Hours"].mean().reindex(["Short", "Medium", "Long"])
    duration_values = [round(float(v), 1) if pd.notna(v) else 0 for v in avg_by_category]

    route_count = int(frame[["Train_No", "Route_Number"]].drop_duplicates().shape[0]) if "Route_Number" in frame else int(frame["Train_No"].nunique())

    route_map = {}
    for train, group in frame.groupby("Train_No", sort=False):
        ordered = group.sort_values("SN", kind="stable")
        route_map[str(train)] = {
            "codes": ordered["Station_Code"].astype(str).str.strip().tolist(),
            "departures": [None if pd.isna(v) else str(v) for v in ordered["Departure_Time"]],
            "arrivals": [None if pd.isna(v) else str(v) for v in ordered["Arrival_time"]],
        }

    stations = (
        frame[["Station_Code", "Station_Name"]].dropna().drop_duplicates()
        .sort_values(["Station_Name", "Station_Code"])
    )
    station_list = [{"code": str(r.Station_Code), "name": str(r.Station_Name)} for r in stations.itertuples(index=False)]

    header_uri = ""
    header_path = ASSETS / "train_header.png"
    if header_path.exists():
        import base64
        header_uri = "data:image/png;base64," + base64.b64encode(header_path.read_bytes()).decode("ascii")

    payload = json.dumps({
        "trains": route_count,
        "stations": int(frame["Station_Name"].nunique()),
        "average": avg_text,
        "routes": route_count,
        "duration": duration_values,
        "categoryCounts": [int(categories["Short"]), int(categories["Medium"]), int(categories["Long"])],
        "topStations": top_stations,
        "stationList": station_list,
        "routeMap": route_map,
    })

    st.markdown("""
    <style>
      html,body,#root{margin:0!important;padding:0!important;overflow:hidden!important;background:#edf4ff!important}
      [data-testid="stAppViewContainer"]{display:none!important}
      [data-testid="stHeader"]{display:none!important}
      [data-testid="stToolbar"]{display:none!important}
      [data-testid="stSidebar"]{display:none!important}
      iframe{position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:100vh!important;border:0!important}
    </style>
    """, unsafe_allow_html=True)

    html = r'''<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;font-family:'Segoe UI',Arial,sans-serif;background:#edf4ff;color:#092d5d}
.app{width:100vw;height:100vh;display:grid;grid-template-columns:150px 1fr;background:#edf4ff}
.sidebar{height:100vh;background:#082e64;color:#fff;position:relative;overflow:hidden}
.brand{position:relative;z-index:2;text-align:center;height:138px;padding-top:20px}
.brand-icon{font-size:46px;line-height:52px}.brand strong{display:block;font-size:20px}.brand span{display:block;font-size:11px;color:#dae6fa;margin-top:2px}
.nav{padding:0 14px}.nav button{width:122px;height:43px;border:0;border-radius:5px;margin:3px 0;background:transparent;color:#fff;text-align:left;font-size:13px;font-weight:700;cursor:pointer;padding-left:10px}.nav button.active,.nav button:hover{background:#2478e8}.nav button i{display:inline-grid;width:20px;font-style:normal;font-size:16px}
.side-footer{position:absolute;bottom:12px;width:150px;text-align:center}.side-train{width:150px;height:118px;object-fit:contain;object-position:center bottom}.side-footer b{display:block;font-size:11px}.side-footer div{font-size:11px;line-height:16px}.side-footer em{display:block;color:#9abafa;font-style:normal;font-size:9px;margin-top:10px}
.main{height:100vh;overflow:hidden;background:#edf4ff}.header{height:82px;background:#082e64 url('__HEADER__') right center/auto 82px no-repeat;display:flex;align-items:center;padding:0 28px;color:#fff}.header h1{font-size:24px;margin:0;line-height:31px}.header p{margin:2px 0 0;font-size:12px;font-weight:700;color:#fff}
.content{height:942px;padding:10px 18px 8px}.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;height:92px}.kpi{background:#fff;border:1px solid #cad8ea;border-radius:8px;display:flex;align-items:center;padding:10px 14px;box-shadow:0 2px 8px rgba(20,60,110,.07)}.kpi-icon{font-size:38px;width:48px}.kpi span{display:block;font-size:12px;font-weight:700;color:#405a78}.kpi strong{display:block;font-size:24px;line-height:28px;color:#082e64}
.charts{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;height:230px;margin-top:10px}.chart{background:#fff;border:1px solid #cad8ea;border-radius:8px;height:220px;padding:10px}.chart h3{font-size:14px;margin:0 0 4px;color:#082e64}.chart-body{height:185px;position:relative}.bar svg,.traffic svg,.donut svg{width:100%;height:100%;overflow:visible}
.route-section{margin-top:8px}.route-title{height:48px;background:#fff;border:1px solid #cad8ea;border-radius:8px;display:flex;align-items:center;padding:0 15px;font-size:16px;font-weight:800}.route-card{height:210px;margin-top:8px;display:grid;grid-template-columns:42% 58%;gap:12px}.route-left,.route-right{background:#fff;border:1px solid #cad8ea;border-radius:8px}.route-left{padding:12px}.field{margin-bottom:8px}.field label{display:block;font-size:11px;font-weight:800;margin-bottom:4px}.field select{width:100%;height:34px;border:1px solid #b8c8df;border-radius:5px;background:#fff;color:#082e64}.route-left button{width:100%;height:40px;border:0;border-radius:5px;background:#2478e8;color:#fff;font-weight:800;cursor:pointer}.route-right{display:grid;grid-template-columns:65% 35%;gap:8px;padding:10px}.results{font-size:11px}.found{color:#079b52;font-weight:800;margin-bottom:7px}.results table{width:100%;border-collapse:collapse;font-size:10px}.results th,.results td{border:1px solid #d6e0ef;padding:5px;text-align:left}.results th{background:#eef4fb}.photo{position:relative;border-radius:7px;overflow:hidden;background:#b7c8d9}.photo img{width:100%;height:100%;object-fit:cover}.photo div{position:absolute;bottom:0;left:0;right:0;height:28px;display:grid;place-items:center;color:#fff;background:rgba(4,43,81,.72);font-size:11px;font-weight:800}
.bottom{height:112px;margin-top:8px;display:grid;grid-template-columns:1fr 1fr 205px;gap:10px}.info{background:#fff;border:1px solid #cad8ea;border-radius:8px;padding:10px 13px}.info h3{font-size:13px;margin:0 0 5px}.info p{font-size:10px;margin:5px 0}.check{color:#20a565;font-weight:900}.hashtags{font-size:9px;font-weight:800;color:#2478e8;margin-top:7px}.python{background:#082e64;border-radius:8px;color:#fff;text-align:center;padding:8px}.python img{width:130px;height:52px}.python strong{display:block;font-size:11px}.python span{display:block;font-size:8px;margin-top:4px;color:#dce8fb}
.page{display:none}.page.active{display:block}.page-title{font-size:16px;font-weight:800;padding:15px}.panel{background:#fff;border:1px solid #cad8ea;border-radius:8px;padding:15px;min-height:300px}.about h2{margin-top:0}.level-tabs{display:flex;gap:6px}.level-tabs button{height:34px;border:1px solid #cad8ea;background:#fff;border-radius:5px;cursor:pointer}.level-tabs button.active{background:#2478e8;color:#fff}
</style></head><body><div class="app">
<aside class="sidebar"><div class="brand"><div class="brand-icon">🚆</div><strong>TrainAnalytics</strong><span>Smart Rail Insights</span></div><nav class="nav"><button class="active" data-page="dashboard"><i>⌂</i>Dashboard</button><button data-page="route"><i>⌕</i>Route Enquiry</button><button data-page="reports"><i>▥</i>Analysis Reports</button><button data-page="about"><i>ⓘ</i>About</button></nav><div class="side-footer"><img class="side-train" src="__SIDETRAIN__"><b>Project by</b><div>Ramya Abothula<br><span>Internship Project</span><br>Sysslan IT Solutions</div><em>#SysslanITSolutions</em></div></aside>
<main class="main"><header class="header"><div><h1>Train Schedule Analysis &amp; Route Enquiry System</h1><p>Explore • Analyze • Plan Your Journey</p></div></header>
<div class="content">
<section id="dashboard" class="page active"><div class="kpis"><div class="kpi"><div class="kpi-icon">🚆</div><div><span>Total Trains</span><strong>__TRAINS__</strong></div></div><div class="kpi"><div class="kpi-icon">📍</div><div><span>Total Stations</span><strong>__STATIONS__</strong></div></div><div class="kpi"><div class="kpi-icon">◷</div><div><span>Avg Journey Duration</span><strong>__AVERAGE__</strong></div></div><div class="kpi"><div class="kpi-icon">⌘</div><div><span>Total Routes</span><strong>__ROUTES__</strong></div></div></div>
<div class="charts"><div class="chart"><h3>Journey Duration by Route Type</h3><div class="chart-body bar" id="durationChart"></div></div><div class="chart"><h3>Top 5 High-Traffic Stations</h3><div class="chart-body traffic" id="trafficChart"></div></div><div class="chart"><h3>Train Distribution</h3><div class="chart-body donut" id="donutChart"></div></div></div>
<div class="route-section"><div class="route-title">🚆 &nbsp; Interactive Route Enquiry</div><div class="route-card"><div class="route-left"><div class="field"><label>Source Station</label><select id="source"><option value="">Search source station</option></select></div><div class="field"><label>Destination Station</label><select id="destination"><option value="">Search destination station</option></select></div><button id="search">⌕ &nbsp; Find Direct Trains</button></div><div class="route-right"><div class="results" id="results">Select stations to find direct trains.</div><div class="photo"><img src="__ROUTETRAIN__"><div>Travel Smart, Travel Better</div></div></div></div></div>
<div class="bottom"><div class="info"><h3>💡 &nbsp; Key Insights</h3><div id="insights"></div></div><div class="info"><h3>🚀 &nbsp; About This Project</h3><p>A comprehensive analysis of Indian train schedules with an interactive route enquiry system, built using Python, Pandas, and Data Visualization techniques.</p><div class="hashtags">#SysslanITSolutions &nbsp; #SysslanProjects &nbsp; #TrainAnalytics</div></div><div class="python"><img src="__PYTHON__"><strong>Powered by Python</strong><span>Data • Analysis • Innovation</span></div></div></section>
<section id="route" class="page"><div class="route-section"><div class="route-title">🚆 &nbsp; Interactive Route Enquiry</div><div class="route-card"><div class="route-left"><div class="field"><label>Source Station</label><select id="source2"><option value="">Search source station</option></select></div><div class="field"><label>Destination Station</label><select id="destination2"><option value="">Search destination station</option></select></div><button id="search2">⌕ &nbsp; Find Direct Trains</button></div><div class="route-right"><div class="results" id="results2">Select stations to find direct trains.</div><div class="photo"><img src="__ROUTETRAIN__"><div>Travel Smart, Travel Better</div></div></div></div></div></section>
<section id="reports" class="page"><div class="panel"><h2>Analysis Reports</h2><p>Dataset-derived tables and six-level internship reports.</p><div class="level-tabs"><button class="active">Level 1</button><button>Level 2</button><button>Level 3</button><button>Level 4</button><button>Level 5</button><button>Level 6</button></div><p>Levels and generated outputs remain in the project <b>outputs/</b> directory.</p></div></section>
<section id="about" class="page"><div class="panel about"><h2>Train Schedule Analysis &amp; Interactive Route Enquiry System</h2><p><b>Project by:</b> Ramya Abothula<br><b>Internship organization:</b> Sysslan IT Solutions</p><h3>Objective</h3><p>Analyze the supplied timetable, calculate verified journey metrics, and provide direct station-to-station enquiry.</p><h3>Six Internship Levels</h3><p>Dataset Review · Data Processing · Data Quality · Basic Analysis · Advanced Pivot/Crosstab · Direct Route Enquiry</p><h3>Technologies</h3><p>Python · Pandas · NumPy · Plotly · Streamlit · Matplotlib · Seaborn</p></div></section>
</div></main></div>
<script>
const DATA=__DATA__;const NS='http://www.w3.org/2000/svg';
function svgEl(tag,a={}){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(a))e.setAttribute(k,v);return e}
function drawDuration(){const el=document.getElementById('durationChart'),W=300,H=185,m={l:35,r:8,t:12,b:32},bw=(W-m.l-m.r)/3*.58,max=Math.max(...DATA.duration,1)*1.12;el.innerHTML='';const s=svgEl('svg',{viewBox:`0 0 ${W} ${H}`});const colors=['#3b82f6','#ff9630','#22a665'],names=['Short Route','Medium Route','Long Route'];for(let i=0;i<4;i++){const y=m.t+(H-m.t-m.b)/3*i;s.append(svgEl('line',{x1:m.l,x2:W-m.r,y1:y,y2:y,stroke:'#dbe5f2','stroke-width':1}))}DATA.duration.forEach((v,i)=>{const x=m.l+i*(W-m.l-m.r)/3+(W-m.l-m.r)/6-bw/2,h=(H-m.t-m.b)*(v/max),y=H-m.b-h;s.append(svgEl('rect',{x,y,width:bw,height:h,rx:2,fill:colors[i]}));const t=svgEl('text',{x:x+bw/2,y:y-5,'text-anchor':'middle','font-size':9,'font-weight':'700',fill:'#082e64'});t.textContent=v+'h';s.append(t);const lab=svgEl('text',{x:x+bw/2,y:H-m.b+15,'text-anchor':'middle','font-size':8,fill:'#082e64'});lab.textContent=names[i];s.append(lab)});el.append(s)}
function drawTraffic(){const el=document.getElementById('trafficChart'),W=300,H=185,m={l:80,r:35,t:10,b:25};el.innerHTML='';const s=svgEl('svg',{viewBox:`0 0 ${W} ${H}`}),max=Math.max(...DATA.topStations.map(x=>x.count),1);DATA.topStations.reverse().forEach((d,i)=>{const y=m.t+i*30,w=(W-m.l-m.r)*d.count/max;s.append(svgEl('rect',{x:m.l,y:y,width:w,height:20,rx:1,fill:'#2478e8'}));const lab=svgEl('text',{x:m.l-6,y:y+14,'text-anchor':'end','font-size':9,fill:'#082e64'});lab.textContent=d.name;s.append(lab);const val=svgEl('text',{x:m.l+w+5,y:y+14,'font-size':9,'font-weight':'700',fill:'#082e64'});val.textContent=d.count>=1000?(d.count/1000).toFixed(1)+'k':d.count;s.append(val)});el.append(s)}
function drawDonut(){const el=document.getElementById('donutChart'),W=330,H=185;el.innerHTML='';const s=svgEl('svg',{viewBox:`0 0 ${W} ${H}`}),cx=72,cy=92,r=48,total=DATA.categoryCounts.reduce((a,b)=>a+b,0)||1,colors=['#3b82f6','#ff9630','#22a665'],names=['Short Route','Medium Route','Long Route'];let start=-90;DATA.categoryCounts.forEach((v,i)=>{const angle=v/total*360,end=start+angle;const p=(a)=>{const rad=a*Math.PI/180;return [cx+r*Math.cos(rad),cy+r*Math.sin(rad)]};const [x1,y1]=p(start),[x2,y2]=p(end),large=end-start>180?1:0;const d=`M ${cx} ${cy} L ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2} Z`;s.append(svgEl('path',{d,fill:colors[i]}));start=end});const hole=svgEl('circle',{cx,cy,r:r*.58,fill:'#fff'});s.append(hole);const center=svgEl('text',{x:cx,y:cy+5,'text-anchor':'middle','font-size':16,'font-weight':'800',fill:'#082e64'});center.textContent='100%';s.append(center);names.forEach((n,i)=>{const y=58+i*32;s.append(svgEl('rect',{x:150,y:y-7,width:10,height:10,rx:3,fill:colors[i]}));const t=svgEl('text',{x:166,y:y+2,'font-size':9,fill:'#082e64'});t.textContent=n+'  '+((DATA.categoryCounts[i]/total)*100).toFixed(1)+'%';s.append(t)});el.append(s)}
function populateSelects(){const choices=['<option value="">Search station</option>'].concat(DATA.stationList.map(x=>`<option value="${x.code}">${x.name} (${x.code})</option>`));['source','destination','source2','destination2'].forEach(id=>{const el=document.getElementById(id);if(el)el.innerHTML=choices.join('')})}
function clockDuration(dep,arr){if(!dep||!arr)return 'Unavailable';const p=x=>{const q=x.split(':').map(Number);return q[0]*3600+(q[1]||0)*60+(q[2]||0)};let d=p(arr)-p(dep);if(d<0)d+=86400;const h=Math.floor(d/3600),m=Math.floor(d%3600/60),s=d%60;return `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`}
function searchDirect(prefix){const source=document.getElementById(prefix?'source2':'source').value,destination=document.getElementById(prefix?'destination2':'destination').value,out=document.getElementById(prefix?'results2':'results');if(!source||!destination){out.innerHTML='Please select both stations.';return}if(source===destination){out.innerHTML='Source and destination must be different stations.';return}const matches=[];for(const [train,route] of Object.entries(DATA.routeMap)){const si=route.codes.indexOf(source);if(si<0)continue;for(let j=si+1;j<route.codes.length;j++){if(route.codes[j]===destination){matches.push({train,departure:route.departures[si]||'Unavailable',arrival:route.arrivals[j]||'Unavailable',duration:clockDuration(route.departures[si],route.arrivals[j])});break}}}matches.sort((a,b)=>String(a.departure).localeCompare(String(b.departure)));if(!matches.length){out.innerHTML='No direct train was found for this station pair.';return}let html=`<div class="found">✓ &nbsp; Direct Trains Found: ${matches.length}</div><table><tr><th>Train Number</th><th>Departure</th><th>Arrival</th><th>Duration</th><th>Route</th></tr>`;matches.slice(0,12).forEach(m=>html+=`<tr><td>${m.train}</td><td>${m.departure}</td><td>${m.arrival}</td><td>${m.duration}</td><td>1</td></tr>`);out.innerHTML=html+'</table>'}
document.querySelectorAll('.nav button').forEach(btn=>btn.onclick=()=>{document.querySelectorAll('.nav button').forEach(b=>b.classList.remove('active'));btn.classList.add('active');document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.getElementById(btn.dataset.page).classList.add('active')});document.getElementById('search').onclick=()=>searchDirect(false);document.getElementById('search2').onclick=()=>searchDirect(true);populateSelects();drawDuration();drawTraffic();drawDonut();const dominant=['Short','Medium','Long'][DATA.categoryCounts.indexOf(Math.max(...DATA.categoryCounts))],longPct=DATA.categoryCounts[2]/(DATA.categoryCounts.reduce((a,b)=>a+b,0)||1)*100,top=DATA.topStations[0];document.getElementById('insights').innerHTML=`<p><span class="check">✓</span> ${top.name} is the busiest station with ${(top.count/1000).toFixed(1)}k distinct trains.</p><p><span class="check">✓</span> ${dominant} routes form the largest route category.</p><p><span class="check">✓</span> Average journey duration is ${DATA.average}.</p><p><span class="check">✓</span> Long routes account for ${longPct.toFixed(1)}% of categorized journeys.</p>`;
</script></body></html>'''

    import base64
    def uri(name: str) -> str:
        path = ASSETS / name
        if not path.exists():
            return ""
        return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")

    html = html.replace("__HEADER__", uri("train_header.png")).replace("__SIDETRAIN__", uri("train_sidebar.png")).replace("__ROUTETRAIN__", uri("train_route.png")).replace("__PYTHON__", uri("python_brand.png"))
    html = html.replace("__TRAINS__", f"{int(frame['Train_No'].nunique()):,}").replace("__STATIONS__", f"{int(frame['Station_Name'].nunique()):,}").replace("__AVERAGE__", avg_text).replace("__ROUTES__", f"{route_count:,}").replace("__DATA__", payload)

    st.markdown("""
    <style>
      html,body{overflow:hidden!important;background:#edf4ff!important}
      [data-testid="stAppViewContainer"]{display:block!important;position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:100vh!important;padding:0!important;margin:0!important}
      [data-testid="stMain"]{position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:100vh!important;padding:0!important;margin:0!important}
      [data-testid="stMainBlockContainer"]{width:100vw!important;height:100vh!important;max-width:none!important;padding:0!important;margin:0!important}
      [data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stSidebar"]{display:none!important}
      [data-testid="stVerticalBlock"]{width:100%!important;height:100vh!important;gap:0!important;padding:0!important}
      iframe{position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:100vh!important;border:0!important;margin:0!important}
    </style>
    """, unsafe_allow_html=True)
    components.html(html, height=1024, width=1536, scrolling=False)


if __name__ == "__main__":
    main()
