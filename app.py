from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st

APP_TITLE = "DailyPlanner｜每日行動規劃助手"
MODEL_ID = "openai/gpt-oss-20b"

st.set_page_config(page_title=APP_TITLE, page_icon="✳️", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Noto+Sans+TC:wght@400;500;600;700;800&display=swap');
:root { --ink:#17352e; --muted:#6d817b; --line:#e2ebe6; --green:#176b55; --paper:#f7faf8; }
html, body, [class*="css"] { font-family:'DM Sans','Noto Sans TC',sans-serif; }
.stApp { background:var(--paper); color:var(--ink); }
.stApp, .stApp p, .stApp label, .stApp li, .stApp span, .stApp div { color:var(--ink); }
[data-testid="stCaptionContainer"] p, [data-testid="stMarkdownContainer"] p { color:#405b51; }
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label { color:#24473b !important; }
[data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stMetricDelta"] { color:#17352e !important; }
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea, [data-baseweb="select"] * { color:#17352e !important; }
[data-baseweb="input"] input::placeholder, [data-baseweb="textarea"] textarea::placeholder { color:#71847c !important; opacity:1; }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] span { color:#17352e; }
[data-testid="stSidebar"] { background:#eef5f1; border-right:1px solid var(--line); }
.block-container { max-width:1180px; padding-top:2rem; padding-bottom:4rem; }
.hero { padding:2rem 2.2rem; border:1px solid #dce9e1; border-radius:24px; background:linear-gradient(120deg,#e8f3ed 0%,#f7faf8 58%,#f2f1e8 100%); margin-bottom:1.3rem; }
.eyebrow { text-transform:uppercase; letter-spacing:.15em; font-size:.72rem; font-weight:700; color:#3b806b; margin-bottom:.55rem; }
.hero h1 { font-size:2.25rem; line-height:1.2; letter-spacing:-.04em; color:var(--ink); margin:0 0 .55rem 0; }
.hero p { color:#60756d; font-size:1rem; margin:0; max-width:690px; }
div[data-testid="stMetric"] { background:white; border:1px solid var(--line); border-radius:16px; padding:1rem; }
.stButton button[kind="primary"] { background:#176b55; border-color:#176b55; }
.stButton button { border-radius:10px; }
.stTabs [data-baseweb="tab-list"] { gap:.5rem; }
.stTabs [data-baseweb="tab"] { background:#edf3ef; color:#24473b !important; border-radius:10px 10px 0 0; padding:.55rem 1rem; }
.stTabs [aria-selected="true"] { background:white !important; color:#17352e !important; }
hr { border-color:var(--line); }
</style>
""", unsafe_allow_html=True)


def get_api_key() -> str | None:
    """從 Streamlit Secrets 讀 Groq key，不在介面顯示或提交 key。"""
    try:
        value = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        value = ""
    return str(value).strip() or None


def make_demo_tasks(goal: str) -> list[dict[str, Any]]:
    """沒有 API key 時提供可操作的展示任務。"""
    return [
        {"title": "釐清成果與評分要求", "description": f"列出「{goal}」需要完成的成果、格式與評分重點。", "estimate_minutes": 35, "importance": 5, "importance_reason": "先確認要求，避免後續做錯方向。", "depends_on": [], "completed": False},
        {"title": "蒐集並整理必要資料", "description": "找出可靠資料來源，整理成可引用的重點與連結。", "estimate_minutes": 70, "importance": 4, "importance_reason": "提供後續內容的依據。", "depends_on": ["釐清成果與評分要求"], "completed": False},
        {"title": "完成主要內容初稿", "description": "依照要求完成可供檢查的第一版內容。", "estimate_minutes": 100, "importance": 5, "importance_reason": "主要成果需要預留修改時間。", "depends_on": ["蒐集並整理必要資料"], "completed": False},
        {"title": "檢查、修正並準備提交", "description": "檢查完整性、格式與錯字，完成最後修改。", "estimate_minutes": 45, "importance": 4, "importance_reason": "降低遺漏並確保成果可提交。", "depends_on": ["完成主要內容初稿"], "completed": False},
    ]


def generate_tasks(goal: str, deadline: date, daily_minutes: int, fixed_events: str) -> list[dict[str, Any]]:
    """呼叫 Groq，要求模型按 JSON Schema 回傳任務，再清理欄位。"""
    api_key = get_api_key()
    if not api_key:
        return make_demo_tasks(goal)
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        schema = {
            "type": "object",
            "properties": {"tasks": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"}, "description": {"type": "string"},
                    "estimate_minutes": {"type": "integer"}, "importance": {"type": "integer"},
                    "importance_reason": {"type": "string"},
                    "depends_on_titles": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "description", "estimate_minutes", "importance", "importance_reason", "depends_on_titles"],
                "additionalProperties": False,
            }}},
            "required": ["tasks"], "additionalProperties": False,
        }
        response = client.chat.completions.create(
            model=MODEL_ID,
            messages=[
                {"role": "system", "content": "你是繁體中文每日行動規劃助手。把目標拆成 4 到 8 個具體、可執行的任務，依真正先後關係填寫 depends_on_titles。估計分鐘數為 15 到 360，重要度為 1 到 5。不要安排使用者的固定行程。只輸出符合 JSON Schema 的內容。"},
                {"role": "user", "content": f"目標：{goal}\n截止日：{deadline.isoformat()}\n每天可投入：{daily_minutes} 分鐘\n固定行程：{fixed_events or '無'}"},
            ],
            response_format={"type": "json_schema", "json_schema": {"name": "planner_tasks", "strict": True, "schema": schema}},
            temperature=0.3,
        )
        data = json.loads(response.choices[0].message.content or "{}")
        raw_tasks = data.get("tasks", [])
        if not isinstance(raw_tasks, list) or not raw_tasks:
            raise ValueError("AI 沒有回傳任務清單")
        titles = [str(item.get("title", "未命名任務")).strip() for item in raw_tasks]
        result = []
        for index, item in enumerate(raw_tasks):
            result.append({
                "title": titles[index] or f"任務 {index + 1}",
                "description": str(item.get("description", "")),
                "estimate_minutes": max(15, min(360, int(item.get("estimate_minutes", 60)))),
                "importance": max(1, min(5, int(item.get("importance", 3)))),
                "importance_reason": str(item.get("importance_reason", "依任務影響與急迫程度判斷。")),
                "depends_on": [str(x) for x in item.get("depends_on_titles", []) if str(x) in titles and str(x) != titles[index]],
                "completed": False,
            })
        return result
    except Exception as exc:
        raise RuntimeError(f"AI 產生任務失敗：{exc}") from exc


def task_order(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """先遵守前置任務，再以重要度決定可執行任務的順序。"""
    remaining = list(tasks)
    ordered: list[dict[str, Any]] = []
    finished: set[str] = set()
    titles = {task["title"] for task in tasks}
    while remaining:
        ready = [task for task in remaining if set(task.get("depends_on", [])) <= finished]
        if not ready:  # 預防錯誤相依造成無限迴圈
            chosen = max(remaining, key=lambda item: int(item.get("importance", 3)))
            chosen["depends_on"] = [x for x in chosen.get("depends_on", []) if x in titles and x in finished]
            ready = [chosen]
        ready.sort(key=lambda item: (-int(item.get("importance", 3)), item["title"].casefold()))
        chosen = ready[0]
        ordered.append(chosen)
        finished.add(chosen["title"])
        remaining.remove(chosen)
    return ordered


def build_schedule(tasks: list[dict[str, Any]], start: date, deadline: date, daily_start: time, daily_end: time, blocked_dates: set[date]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """依任務順序安排每日工作時段，並回報截止日前排不下的任務。"""
    daily_minutes = int((datetime.combine(start, daily_end) - datetime.combine(start, daily_start)).total_seconds() // 60)
    days: list[date] = []
    day = start
    while day <= deadline:
        if day not in blocked_dates:
            days.append(day)
        day += timedelta(days=1)
    plan = [{"date": day, "items": [], "total": 0, "cursor": daily_start} for day in days]
    unscheduled: list[dict[str, Any]] = []
    cursor = 0
    for task in task_order(tasks):
        if task.get("completed", False):
            continue
        left = max(1, int(task.get("estimate_minutes", 30)))
        while left > 0 and cursor < len(plan):
            available = daily_minutes - plan[cursor]["total"]
            if available <= 0:
                cursor += 1
                continue
            chunk = min(left, available)
            slot_start = plan[cursor]["cursor"]
            slot_end = (datetime.combine(plan[cursor]["date"], slot_start) + timedelta(minutes=chunk)).time()
            event_id = f"task-{tasks.index(task)}-{plan[cursor]['date'].isoformat()}-part-{len(plan[cursor]['items'])}"
            plan[cursor]["items"].append({"id": event_id, "title": task["title"], "minutes": chunk, "importance": task["importance"], "start": slot_start.strftime("%H:%M"), "end": slot_end.strftime("%H:%M")})
            plan[cursor]["cursor"] = slot_end
            plan[cursor]["total"] += chunk
            left -= chunk
            if left > 0:
                cursor += 1
        if left:
            unscheduled.append({"title": task["title"], "remaining_minutes": left})
    return [item for item in plan if item["items"]], unscheduled


def calendar_events(plan: list[dict[str, Any]], overrides: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Convert scheduled task blocks to FullCalendar timed events."""
    events = []
    for day in plan:
        for item in day["items"]:
            start = f"{day['date'].isoformat()}T{item['start']}:00"
            end = f"{day['date'].isoformat()}T{item['end']}:00"
            override = overrides.get(item["id"])
            if override:
                start, end = override["start"], override["end"]
            events.append({
                "id": item["id"], "title": f"{item['title']} · {item['minutes']} 分",
                "start": start, "end": end, "allDay": False, "editable": True,
                "durationEditable": False, "backgroundColor": "#176B55", "borderColor": "#176B55",
                "textColor": "#FFFFFF", "extendedProps": {"task_title": item["title"], "minutes": item["minutes"]},
            })
    return events


def plan_from_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build the readable day list from calendar positions, including dragged events."""
    grouped: dict[date, dict[str, Any]] = {}
    for event in events:
        start = datetime.fromisoformat(event["start"].replace("Z", "+00:00")).replace(tzinfo=None)
        end = datetime.fromisoformat(event["end"].replace("Z", "+00:00")).replace(tzinfo=None)
        day = start.date()
        entry = grouped.setdefault(day, {"date": day, "items": [], "total": 0})
        minutes = int((end - start).total_seconds() // 60)
        entry["items"].append({"title": event["extendedProps"]["task_title"], "minutes": minutes, "start": start.strftime("%H:%M"), "end": end.strftime("%H:%M")})
        entry["total"] += minutes
    return [grouped[day] for day in sorted(grouped)]


def apply_calendar_changes(events: list[dict[str, Any]], overrides: dict[str, dict[str, str]], deadline: date, work_start: time, work_end: time) -> tuple[dict[str, dict[str, str]], str | None]:
    """Accept dragged events only when they stay in the work window and do not overlap."""
    parsed: list[tuple[str, datetime, datetime]] = []
    for event in events:
        try:
            start = datetime.fromisoformat(event["start"].replace("Z", "+00:00")).replace(tzinfo=None)
            end = datetime.fromisoformat(event["end"].replace("Z", "+00:00")).replace(tzinfo=None)
        except (KeyError, TypeError, ValueError):
            continue
        if start.date() < date.today() or start.date() > deadline:
            return overrides, "任務只能移動到今天至截止日之間。"
        if start.time() < work_start or end.time() > work_end:
            return overrides, f"請將任務排在每日可安排時段 {work_start:%H:%M}–{work_end:%H:%M} 內。"
        parsed.append((str(event.get("id", "")), start, end))
    for index, (event_id, start, end) in enumerate(parsed):
        if any(event_id != other_id and start < other_end and end > other_start for other_id, other_start, other_end in parsed[index + 1:]):
            return overrides, "這個時段已經有其他任務，請拖曳到空白時段。"
    updated = dict(overrides)
    for event_id, start, end in parsed:
        if event_id:
            updated[event_id] = {"start": start.isoformat(timespec="seconds"), "end": end.isoformat(timespec="seconds")}
    return updated, None


def parse_blocked_dates(raw: str) -> set[date]:
    result: set[date] = set()
    for value in raw.split(","):
        try:
            if value.strip():
                result.add(date.fromisoformat(value.strip()))
        except ValueError:
            pass
    return result


if "tasks" not in st.session_state:
    st.session_state.tasks = []
if "last_goal" not in st.session_state:
    st.session_state.last_goal = ""
if "calendar_overrides" not in st.session_state:
    st.session_state.calendar_overrides = {}


with st.sidebar:
    st.markdown("### ✳️ DailyPlanner")
    st.caption("把腦中的待辦，變成今天能做的一步。")
    st.divider()
    st.markdown("#### 新增規劃")
    goal = st.text_area("你接下來要完成什麼？", placeholder="例如：下週五前完成生物統計期末報告", height=115)
    deadline = st.date_input("最晚完成日期", value=date.today() + timedelta(days=7), min_value=date.today())
    time_col1, time_col2 = st.columns(2)
    with time_col1:
        daily_start = st.time_input("可安排時間起", value=time(9, 0), step=timedelta(minutes=15))
    with time_col2:
        daily_end = st.time_input("可安排時間迄", value=time(21, 0), step=timedelta(minutes=15))
    daily_minutes = int((datetime.combine(date.today(), daily_end) - datetime.combine(date.today(), daily_start)).total_seconds() // 60)
    st.caption(f"每日可安排 {max(0, daily_minutes)} 分鐘｜拖曳時保留任務長度")
    blocked_text = st.text_input("不能安排的日期（選填）", placeholder="2026-12-20, 2026-12-22")
    fixed_note = st.text_area("固定行程備註（AI 參考，可留空）", placeholder="例如：週二、週四晚上有課", height=75)
    ai_enabled = bool(get_api_key())
    st.caption("AI 模式已連線" if ai_enabled else "展示模式｜加入 Groq 金鑰後啟用 AI 拆解")
    if st.button("✦ 產生我的計畫", type="primary", use_container_width=True):
        if not goal.strip():
            st.warning("先寫下你要完成的目標。")
        elif daily_end <= daily_start:
            st.warning("每日可安排時間的結束時間要晚於開始時間。")
        else:
            with st.spinner("正在拆解目標與安排步驟…"):
                try:
                    st.session_state.tasks = generate_tasks(goal.strip(), deadline, daily_minutes, "；".join(x for x in [blocked_text, fixed_note] if x))
                    st.session_state.last_goal = goal.strip()
                    st.session_state.last_deadline = deadline
                    st.session_state.last_daily_minutes = daily_minutes
                    st.session_state.last_daily_start = daily_start
                    st.session_state.last_daily_end = daily_end
                    st.session_state.last_blocked = blocked_text
                    st.session_state.calendar_overrides = {}
                    st.success("計畫已建立！")
                except Exception as exc:
                    st.error(str(exc))
    st.divider()
    st.caption("任務保存在目前工作階段。使用下載按鈕備份 JSON。")


st.markdown("""
<div class="hero">
  <div class="eyebrow">YOUR DAY, WITH A PLAN</div>
  <h1>把大目標，拆成今天的一小步。</h1>
  <p>輸入你要完成的事，DailyPlanner 協助整理優先順序、估算時間，再排成每天做得到的行動。</p>
</div>
""", unsafe_allow_html=True)

if not st.session_state.tasks:
    st.info("從左側輸入一項工作，按「產生我的計畫」開始。尚未設定 AI 金鑰時，網站會建立範例任務，方便預覽操作流程。")
    st.markdown("#### 一次規劃會完成三件事")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**01 · 拆解目標**\n\n把模糊的工作整理成具體小任務。")
    c2.markdown("**02 · 排出節奏**\n\n參考重要度、前後順序與每日可用時間。")
    c3.markdown("**03 · 跟上進度**\n\n勾選已完成事項，查看更新後的計畫。")
else:
    current_goal = st.session_state.get("last_goal", "我的行動計畫")
    current_deadline = st.session_state.get("last_deadline", date.today() + timedelta(days=7))
    current_daily_start = st.session_state.get("last_daily_start", time(9, 0))
    current_daily_end = st.session_state.get("last_daily_end", time(21, 0))
    current_daily = int((datetime.combine(date.today(), current_daily_end) - datetime.combine(date.today(), current_daily_start)).total_seconds() // 60)
    blocked_dates = parse_blocked_dates(st.session_state.get("last_blocked", ""))
    today = date.today()
    plan, unscheduled = build_schedule(st.session_state.tasks, today, current_deadline, current_daily_start, current_daily_end, blocked_dates)
    events = calendar_events(plan, st.session_state.calendar_overrides)
    visible_plan = plan_from_events(events)

    st.markdown(f"### {current_goal}")
    st.caption(f"截止 {current_deadline.strftime('%Y 年 %m 月 %d 日')}　·　每日可安排 {current_daily_start:%H:%M}–{current_daily_end:%H:%M}")
    total_minutes = sum(int(task["estimate_minutes"]) for task in st.session_state.tasks if not task.get("completed"))
    done_count = sum(bool(task.get("completed")) for task in st.session_state.tasks)
    m1, m2, m3 = st.columns(3)
    m1.metric("待完成任務", f"{len(st.session_state.tasks) - done_count} 項")
    m2.metric("預估剩餘投入", f"{total_minutes // 60} 小時 {total_minutes % 60} 分")
    m3.metric("每日行動", f"{len(visible_plan)} 天")

    tab_calendar, tab_plan, tab_tasks, tab_export = st.tabs(["🗓️ 月曆", "☀️ 每日計畫", "☑️ 任務清單", "↗ 匯出與說明"])
    with tab_calendar:
        st.markdown("#### 月曆行程")
        st.caption("任務會顯示確切起訖時間。按住任務拖到其他日期即可改期；時段需在每日可安排時間內，且不能與其他任務重疊。")
        try:
            from streamlit_calendar import calendar
            calendar_result = calendar(
                events=events,
                options={
                    "initialView": "dayGridMonth", "initialDate": today.isoformat(),
                    "editable": True, "eventStartEditable": True, "eventDurationEditable": False,
                    "headerToolbar": {"left": "today prev,next", "center": "title", "right": "dayGridMonth,timeGridWeek,timeGridDay"},
                    "timeZone": "local", "dayMaxEvents": 4, "height": 690, "displayEventTime": True,
                },
                callbacks=["eventChange"],
                key="dailyplanner_calendar",
            )
            if isinstance(calendar_result, dict) and calendar_result.get("callback") == "eventChange":
                changed = calendar_result.get("eventChange", {}).get("event", {})
                candidate_events = [dict(event) for event in events]
                for candidate in candidate_events:
                    if candidate.get("id") == changed.get("id"):
                        candidate.update({"start": changed.get("start"), "end": changed.get("end")})
                        break
                updated, error = apply_calendar_changes(candidate_events, st.session_state.calendar_overrides, current_deadline, current_daily_start, current_daily_end)
                if error:
                    st.error(error)
                else:
                    st.session_state.calendar_overrides = updated
                    st.toast("已更新任務日期與時段")
                    st.rerun()
        except ImportError:
            st.error("月曆元件尚未安裝。請確認 requirements.txt 包含 streamlit-calendar。")
        except Exception as exc:
            st.error(f"月曆載入失敗：{exc}")

    with tab_plan:
        st.markdown("#### 接下來的行動")
        if visible_plan:
            for entry in visible_plan:
                label = "今天" if entry["date"] == today else entry["date"].strftime("%m/%d · %a")
                with st.container(border=True):
                    left, right = st.columns([1.1, 4])
                    left.markdown(f"**{label}**")
                    left.caption(f"{entry['total']} 分鐘")
                    with right:
                        for item in entry["items"]:
                            st.markdown(f"• {item['title']}　`{item['start']}–{item['end']}`")
        else:
            st.success("目前沒有待排任務，全部完成了！")
        if unscheduled:
            st.warning("以目前的每日時間無法在截止日前排完。請增加可投入時間、延後截止日，或調整任務估時。")
            for item in unscheduled:
                st.write(f"• {item['title']}：還有 {item['remaining_minutes']} 分鐘未排入")
        st.markdown("#### 優先順序與原因")
        for rank, task in enumerate(task_order(st.session_state.tasks), start=1):
            if task.get("completed"):
                continue
            with st.expander(f"{rank}. {task['title']}　·　重要度 {task['importance']}/5"):
                st.write(task.get("description", ""))
                st.caption(task.get("importance_reason", ""))
                if task.get("depends_on"):
                    st.caption("先完成：" + "、".join(task["depends_on"]))

    with tab_tasks:
        st.markdown("#### 任務清單")
        st.caption("完成任務後勾選方框；任務估時與重要度可以直接修改。每日計畫會跟著更新。")
        for index, task in enumerate(st.session_state.tasks):
            with st.container(border=True):
                col_done, col_text, col_min, col_importance = st.columns([0.55, 3.4, 1.3, 1.4])
                with col_done:
                    task["completed"] = st.checkbox("完成", value=task.get("completed", False), key=f"done_{index}", label_visibility="collapsed")
                with col_text:
                    task["title"] = st.text_input("任務", value=task["title"], key=f"title_{index}", label_visibility="collapsed")
                    st.caption(task.get("description", ""))
                with col_min:
                    task["estimate_minutes"] = st.number_input("分鐘", min_value=15, max_value=600, step=15, value=int(task["estimate_minutes"]), key=f"minutes_{index}")
                with col_importance:
                    task["importance"] = st.select_slider("重要度", options=[1, 2, 3, 4, 5], value=int(task["importance"]), key=f"importance_{index}")
        with st.form("add_task_form", clear_on_submit=True):
            st.markdown("##### 手動新增一項")
            new_title = st.text_input("任務名稱", placeholder="例如：整理報告引用資料")
            new_minutes = st.number_input("預估分鐘", min_value=15, max_value=600, value=30, step=15)
            submitted = st.form_submit_button("新增任務")
            if submitted and new_title.strip():
                st.session_state.tasks.append({"title": new_title.strip(), "description": "由使用者新增。", "estimate_minutes": int(new_minutes), "importance": 3, "importance_reason": "手動新增任務，請自行調整重要度。", "depends_on": [], "completed": False})
                st.rerun()

    with tab_export:
        st.markdown("#### 匯出你的計畫")
        export_data = {"goal": current_goal, "deadline": current_deadline.isoformat(), "daily_start": current_daily_start.isoformat(), "daily_end": current_daily_end.isoformat(), "tasks": st.session_state.tasks, "calendar_overrides": st.session_state.calendar_overrides}
        st.download_button("下載任務備份（JSON）", data=json.dumps(export_data, ensure_ascii=False, indent=2), file_name="daywell_plan.json", mime="application/json")
        st.markdown("#### 使用提醒")
        st.write("AI 提供任務拆解與估時建議，請按自己的狀況檢查並修改。Python 依每日可安排時段計算任務時間，月曆可拖曳改期；若工作量太多，未排入的時間會顯示在每日計畫中。")
        st.caption(f"AI 模型：Groq `{MODEL_ID}`。沒有 API 金鑰時會以內建範例任務展示。")

st.divider()
st.caption("DailyPlanner · 每一次只安排下一步，就能穩穩向前。")
