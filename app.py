from __future__ import annotations

import json
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st
from streamlit_extras.local_storage_manager import local_storage_manager

APP_TITLE = "DailyPlanner｜每日行動規劃助手"
MODEL_ID = "openai/gpt-oss-20b"
PROJECT_COLORS = ["#176B55", "#4A6FA5", "#A65C7A", "#B27335", "#6F5AA8", "#2E8F8A", "#7A8D32"]


def color_for_project(project: str) -> str:
    """Return a stable calendar color for each project name."""
    color_index = sum((position + 1) * ord(char) for position, char in enumerate(project)) % len(PROJECT_COLORS)
    return PROJECT_COLORS[color_index]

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
.fc-event-title { white-space:pre-line; line-height:1.25; }
.fc-daygrid-event { white-space:pre-line; }
hr { border-color:var(--line); }
</style>
""", unsafe_allow_html=True)

# Browser localStorage keeps each viewer's plan on that device and browser.
local_store = local_storage_manager(key="dailyplanner_local_store")
if not local_store.ready():
    st.info("正在讀取這台裝置上的 DailyPlanner 資料…")
    st.stop()
saved_payload = local_store.get("dailyplanner_data", {})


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
        {"title": "釐清成果與評分要求", "description": "列出目標需要完成的成果、格式與評分重點。", "estimate_minutes": 35, "importance": 5, "importance_reason": "先確認要求，避免後續做錯方向。", "depends_on": [], "completed": False},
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
                {"role": "system", "content": "你是使用臺灣繁體中文的每日行動規劃助手。將目標拆成 4 到 8 個具體、可執行的任務。所有給使用者閱讀的文字欄位都必須使用臺灣繁體中文，包括 title、description、importance_reason 和 depends_on_titles；即使使用者以英文或其他語言輸入，也要以繁體中文回答。避免簡體字和整句英文，專有名詞可保留原文並以繁體中文補充說明。depends_on_titles 必須完全使用對應任務的 title。依真正先後關係填寫前置任務。估計分鐘數為 15 到 360，重要度為 1 到 5。不要安排使用者的固定行程。只輸出符合 JSON Schema 的內容。"},
                {"role": "user", "content": f"請將以下目標拆解成繁體中文任務：\n目標：{goal}\n截止日：{deadline.isoformat()}\n每天可投入：{daily_minutes} 分鐘\n固定行程：{fixed_events or '無'}"},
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
        ready.sort(key=lambda item: (item.get("deadline", "9999-12-31"), -int(item.get("importance", 3)), item["title"].casefold()))
        chosen = ready[0]
        ordered.append(chosen)
        finished.add(chosen["title"])
        remaining.remove(chosen)
    return ordered


def build_schedule(tasks: list[dict[str, Any]], start: date, deadline: date, daily_start: time, daily_end: time, blocked_dates: set[date], fixed_events: list[dict[str, Any]], one_time_events: list[dict[str, Any]], locked_overrides: dict[str, dict[str, str]] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """每個拆解批次每日最多排一項任務；不同批次可共用日期的空檔。"""
    days: list[date] = []
    day = start
    while day <= deadline:
        if day not in blocked_dates:
            days.append(day)
        day += timedelta(days=1)
    locked_by_day: dict[date, list[dict[str, Any]]] = {}
    locked_minutes: dict[int, int] = {}
    locked_overrides = locked_overrides or {}
    for event_id, value in locked_overrides.items():
        if not event_id.startswith("task-"):
            continue
        try:
            task_index = int(event_id.split("-")[1])
            locked_start = datetime.fromisoformat(value["start"].replace("Z", "+00:00")).replace(tzinfo=None)
            locked_end = datetime.fromisoformat(value["end"].replace("Z", "+00:00")).replace(tzinfo=None)
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        if task_index >= len(tasks) or locked_start.date() < start or locked_start.date() > deadline:
            continue
        duration = max(0, int((locked_end - locked_start).total_seconds() // 60))
        if duration <= 0:
            continue
        locked_minutes[task_index] = locked_minutes.get(task_index, 0) + duration
        locked_by_day.setdefault(locked_start.date(), []).append({
            "id": event_id, "task_index": task_index, "title": tasks[task_index]["title"],
            "batch_id": tasks[task_index].get("batch_id", tasks[task_index].get("project", "legacy")),
            "project": tasks[task_index].get("project", ""),
            "minutes": duration, "importance": tasks[task_index].get("importance", 3),
            "start": locked_start.strftime("%H:%M"), "end": locked_end.strftime("%H:%M"),
        })

    plan = []
    busy_by_day: dict[date, list[tuple[time, time]]] = {}
    for day in days:
        busy = []
        for event in fixed_events:
            if day.weekday() in event.get("weekdays", []):
                busy.append((time.fromisoformat(event["start"]), time.fromisoformat(event["end"])))
        for event in one_time_events:
            if event.get("date") == day.isoformat():
                busy.append((time.fromisoformat(event["start"]), time.fromisoformat(event["end"])))
        busy.extend((time.fromisoformat(event["start"]), time.fromisoformat(event["end"])) for event in locked_by_day.get(day, []))
        busy_by_day[day] = busy
        locked_items = locked_by_day.get(day, [])
        plan.append({"date": day, "items": [dict(item) for item in locked_items], "total": sum(item["minutes"] for item in locked_items), "batch_tasks": {item["batch_id"]: item["task_index"] for item in locked_items}})
    unscheduled: list[dict[str, Any]] = []

    def free_slots(day_plan: dict[str, Any]) -> list[tuple[time, time]]:
        day = day_plan["date"]
        busy = list(busy_by_day.get(day, []))
        for item in day_plan["items"]:
            busy.append((time.fromisoformat(item["start"]), time.fromisoformat(item["end"])))
        busy.sort()
        result = []
        slot_start = daily_start
        for busy_start, busy_end in busy:
            if busy_end <= daily_start or busy_start >= daily_end:
                continue
            busy_start = max(busy_start, daily_start)
            busy_end = min(busy_end, daily_end)
            if busy_start > slot_start:
                result.append((slot_start, busy_start))
            slot_start = max(slot_start, busy_end)
        if slot_start < daily_end:
            result.append((slot_start, daily_end))
        return result

    for task in task_order(tasks):
        task_index = tasks.index(task)
        if task.get("completed", False):
            continue
        left = max(0, int(task.get("estimate_minutes", 30)) - locked_minutes.get(task_index, 0))
        if left == 0:
            continue
        task_deadline = date.fromisoformat(task["deadline"]) if task.get("deadline") else deadline
        batch_id = task.get("batch_id", task.get("project", "legacy"))
        for day_plan in plan:
            if left <= 0:
                break
            if day_plan["date"] > task_deadline:
                break
            existing_task_for_batch = day_plan["batch_tasks"].get(batch_id)
            if existing_task_for_batch is not None and existing_task_for_batch != task_index:
                continue
            slots = free_slots(day_plan)
            for free_start, free_end in slots:
                if left <= 0:
                    break
                available = int((datetime.combine(day_plan["date"], free_end) - datetime.combine(day_plan["date"], free_start)).total_seconds() // 60)
                if available <= 0:
                    continue
                chunk = min(left, available)
                slot_end = (datetime.combine(day_plan["date"], free_start) + timedelta(minutes=chunk)).time()
                event_id = f"task-{task_index}-{day_plan['date'].isoformat()}-batch-{batch_id}-part-{len(day_plan['items'])}"
                day_plan["items"].append({"id": event_id, "title": task["title"], "project": task.get("project", ""), "batch_id": batch_id, "minutes": chunk, "importance": task["importance"], "start": free_start.strftime("%H:%M"), "end": slot_end.strftime("%H:%M")})
                day_plan["batch_tasks"][batch_id] = task_index
                day_plan["total"] += chunk
                left -= chunk
        if left:
            unscheduled.append({"title": task["title"], "remaining_minutes": left})
    return [item for item in plan if item["items"]], unscheduled


def calendar_events(plan: list[dict[str, Any]], overrides: dict[str, dict[str, str]], start: date, deadline: date, fixed_events: list[dict[str, Any]], one_time_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert scheduled task blocks to FullCalendar timed events."""
    events = []

    def two_line_title(event_start: str, event_end: str, name: str) -> str:
        start_label = datetime.fromisoformat(event_start.replace("Z", "+00:00")).strftime("%H:%M")
        end_label = datetime.fromisoformat(event_end.replace("Z", "+00:00")).strftime("%H:%M")
        return f"{start_label}–{end_label}\n{name}"

    for day in plan:
        for item in day["items"]:
            event_start = f"{day['date'].isoformat()}T{item['start']}:00"
            event_end = f"{day['date'].isoformat()}T{item['end']}:00"
            override = overrides.get(item["id"])
            if override:
                event_start, event_end = override["start"], override["end"]
            task_color = color_for_project(item.get("project", "DailyPlanner"))
            events.append({
                "id": item["id"], "title": two_line_title(event_start, event_end, item["title"]),
                "start": event_start, "end": event_end, "allDay": False, "editable": True,
                "durationEditable": False, "display": "list-item", "backgroundColor": task_color, "borderColor": task_color,
                "textColor": "#17352E", "extendedProps": {"task_title": item["title"], "minutes": item["minutes"]},
            })
    day = start
    while day <= deadline:
        for index, event in enumerate(fixed_events):
            if day.weekday() in event.get("weekdays", []):
                fixed_start = time.fromisoformat(event["start"]).strftime("%H:%M:%S")
                fixed_end = time.fromisoformat(event["end"]).strftime("%H:%M:%S")
                event_start = f"{day.isoformat()}T{fixed_start}"
                event_end = f"{day.isoformat()}T{fixed_end}"
                events.append({"id": f"fixed-{index}-{day.isoformat()}", "title": two_line_title(event_start, event_end, event["title"]), "start": event_start, "end": event_end, "allDay": False, "editable": False, "display": "list-item", "backgroundColor": "#C58A22", "borderColor": "#C58A22", "textColor": "#17352E"})
        day += timedelta(days=1)
    for index, event in enumerate(one_time_events):
        once_start = time.fromisoformat(event["start"]).strftime("%H:%M:%S")
        once_end = time.fromisoformat(event["end"]).strftime("%H:%M:%S")
        event_start = f"{event['date']}T{once_start}"
        event_end = f"{event['date']}T{once_end}"
        events.append({"id": f"once-{index}-{event['date']}", "title": two_line_title(event_start, event_end, event["title"]), "start": event_start, "end": event_end, "allDay": False, "editable": False, "display": "list-item", "backgroundColor": "#8B5E91", "borderColor": "#8B5E91", "textColor": "#17352E"})
    return events


def plan_from_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build the readable day list from calendar positions, including dragged events."""
    grouped: dict[date, dict[str, Any]] = {}
    for event in events:
        # Daily plan shows movable task blocks; fixed and one-off events stay on the calendar.
        if not str(event.get("id", "")).startswith("task-"):
            continue
        start = datetime.fromisoformat(event["start"].replace("Z", "+00:00")).replace(tzinfo=None)
        end = datetime.fromisoformat(event["end"].replace("Z", "+00:00")).replace(tzinfo=None)
        day = start.date()
        entry = grouped.setdefault(day, {"date": day, "items": [], "total": 0})
        minutes = int((end - start).total_seconds() // 60)
        entry["items"].append({"title": event["extendedProps"]["task_title"], "minutes": minutes, "start": start.strftime("%H:%M"), "end": end.strftime("%H:%M")})
        entry["total"] += minutes
    return [grouped[day] for day in sorted(grouped)]


def apply_calendar_changes(events: list[dict[str, Any]], overrides: dict[str, dict[str, str]], deadline: date, work_start: time, work_end: time, blocked_dates: set[date]) -> tuple[dict[str, dict[str, str]], str | None]:
    """Accept dragged events only when they stay in the work window and do not overlap."""
    parsed: list[tuple[str, datetime, datetime]] = []
    for event in events:
        try:
            start = datetime.fromisoformat(event["start"].replace("Z", "+00:00")).replace(tzinfo=None)
            end = datetime.fromisoformat(event["end"].replace("Z", "+00:00")).replace(tzinfo=None)
        except (KeyError, TypeError, ValueError):
            continue
        is_task_event = str(event.get("id", "")).startswith("task-")
        if is_task_event and (start.date() < date.today() or start.date() > deadline):
            return overrides, "任務只能移動到今天至截止日之間。"
        if is_task_event and start.date() in blocked_dates:
            return overrides, "這一天已設定為不能安排，請把任務移到其他日期。"
        if is_task_event and (start.time() < work_start or end.time() > work_end):
            return overrides, f"請將任務排在每日可安排時段 {work_start:%H:%M}–{work_end:%H:%M} 內。"
        parsed.append((str(event.get("id", "")), start, end))
    for index, (event_id, start, end) in enumerate(parsed):
        if any(event_id != other_id and (event_id.startswith("task-") or other_id.startswith("task-")) and start < other_end and end > other_start for other_id, other_start, other_end in parsed[index + 1:]):
            return overrides, "這個時段已經有其他任務，請拖曳到空白時段。"
    updated = dict(overrides)
    for event_id, start, end in parsed:
        if event_id.startswith("task-"):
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
if "calendar_change_signature" not in st.session_state:
    st.session_state.calendar_change_signature = ""
if "calendar_instance" not in st.session_state:
    st.session_state.calendar_instance = 0
if "calendar_message" not in st.session_state:
    st.session_state.calendar_message = ""
if "fixed_events" not in st.session_state:
    st.session_state.fixed_events = saved_payload.get("fixed_events", []) if isinstance(saved_payload, dict) else []
if "one_time_events" not in st.session_state:
    st.session_state.one_time_events = saved_payload.get("one_time_events", []) if isinstance(saved_payload, dict) else []
if "storage_hydrated" not in st.session_state:
    if isinstance(saved_payload, dict) and saved_payload:
        st.session_state.tasks = saved_payload.get("tasks", [])
        st.session_state.last_goal = saved_payload.get("goal", "")
        if saved_payload.get("deadline"):
            st.session_state.last_deadline = date.fromisoformat(saved_payload["deadline"])
        if saved_payload.get("daily_start"):
            st.session_state.last_daily_start = time.fromisoformat(saved_payload["daily_start"])
        if saved_payload.get("daily_end"):
            st.session_state.last_daily_end = time.fromisoformat(saved_payload["daily_end"])
        st.session_state.last_blocked = saved_payload.get("blocked_dates", "")
        st.session_state.calendar_overrides = saved_payload.get("calendar_overrides", {})
    st.session_state.storage_hydrated = True

# Migrate older saved plans: previously tasks only carried a project name.
legacy_batches: dict[str, str] = {}
for task in st.session_state.tasks:
    if not task.get("batch_id"):
        legacy_project = task.get("project", st.session_state.get("last_goal", "舊計畫"))
        if legacy_project not in legacy_batches:
            legacy_batches[legacy_project] = f"legacy-{len(legacy_batches)}"
        task["batch_id"] = legacy_batches[legacy_project]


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
    with st.expander("＋ 新增每週固定行程"):
        with st.form("fixed_event_form", clear_on_submit=True):
            fixed_title = st.text_input("行程名稱", placeholder="例如：生理學上課")
            fixed_days = st.multiselect("每週重複日", options=list(range(7)), format_func=lambda n: ["週一", "週二", "週三", "週四", "週五", "週六", "週日"][n])
            fixed_start = st.time_input("固定行程開始", value=time(18, 0), key="fixed_start_input", step=timedelta(minutes=15))
            fixed_end = st.time_input("固定行程結束", value=time(20, 0), key="fixed_end_input", step=timedelta(minutes=15))
            add_fixed = st.form_submit_button("加入固定行程")
            if add_fixed:
                if not fixed_title.strip() or not fixed_days or fixed_end <= fixed_start:
                    st.warning("請填寫名稱、至少選一天，並確認結束時間晚於開始時間。")
                else:
                    st.session_state.fixed_events.append({"title": fixed_title.strip(), "weekdays": fixed_days, "start": fixed_start.isoformat(), "end": fixed_end.isoformat()})
                    st.rerun()
    with st.expander("＋ 新增已確定的單次行程"):
        with st.form("one_time_event_form", clear_on_submit=True):
            once_title = st.text_input("單次行程名稱", placeholder="例如：看牙醫")
            once_date = st.date_input("行程日期", value=date.today())
            once_start = st.time_input("單次行程開始", value=time(14, 0), key="once_start_input", step=timedelta(minutes=15))
            once_end = st.time_input("單次行程結束", value=time(15, 0), key="once_end_input", step=timedelta(minutes=15))
            add_once = st.form_submit_button("加入單次行程")
            if add_once:
                if not once_title.strip() or once_end <= once_start:
                    st.warning("請填寫行程名稱，並確認結束時間晚於開始時間。")
                else:
                    st.session_state.one_time_events.append({"title": once_title.strip(), "date": once_date.isoformat(), "start": once_start.isoformat(), "end": once_end.isoformat()})
                    st.rerun()
    for index, event in enumerate(st.session_state.fixed_events):
        day_names = "、".join(["一", "二", "三", "四", "五", "六", "日"][n] for n in event.get("weekdays", []))
        row1, row2 = st.columns([4, 1])
        row1.caption(f"每週{day_names} {event['start']}–{event['end']}｜{event['title']}")
        if row2.button("刪除", key=f"remove_fixed_{index}"):
            st.session_state.fixed_events.pop(index)
            st.rerun()
    for index, event in enumerate(st.session_state.one_time_events):
        row1, row2 = st.columns([4, 1])
        row1.caption(f"{event['date']} {event['start']}–{event['end']}｜{event['title']}")
        if row2.button("刪除", key=f"remove_once_{index}"):
            st.session_state.one_time_events.pop(index)
            st.rerun()
    ai_enabled = bool(get_api_key())
    st.caption("AI 模式已連線" if ai_enabled else "展示模式｜加入 Groq 金鑰後啟用 AI 拆解")
    if st.button("✦ 加入這項計畫", type="primary", use_container_width=True):
        if not goal.strip():
            st.warning("先寫下你要完成的目標。")
        elif daily_end <= daily_start:
            st.warning("每日可安排時間的結束時間要晚於開始時間。")
        else:
            with st.spinner("正在拆解目標與安排步驟…"):
                try:
                    previous_tasks = st.session_state.tasks
                    previous_overrides = dict(st.session_state.calendar_overrides)
                    previous_deadline = st.session_state.get("last_deadline", date.today() + timedelta(days=7))
                    previous_start = st.session_state.get("last_daily_start", daily_start)
                    previous_end = st.session_state.get("last_daily_end", daily_end)
                    previous_blocked_text = st.session_state.get("last_blocked", "")
                    if previous_tasks:
                        for previous_task in previous_tasks:
                            previous_task.setdefault("project", st.session_state.get("last_goal", "先前計畫"))
                            previous_task.setdefault("deadline", previous_deadline.isoformat())
                            previous_task.setdefault("batch_id", f"legacy-{previous_task['project']}")
                        previous_blocked = parse_blocked_dates(previous_blocked_text)
                        previous_plan, _ = build_schedule(previous_tasks, date.today(), previous_deadline, previous_start, previous_end, previous_blocked, st.session_state.fixed_events, st.session_state.one_time_events, previous_overrides)
                        previous_events = calendar_events(previous_plan, previous_overrides, date.today(), previous_deadline, st.session_state.fixed_events, st.session_state.one_time_events)
                        for previous_event in previous_events:
                            if str(previous_event.get("id", "")).startswith("task-"):
                                previous_overrides[previous_event["id"]] = {"start": previous_event["start"], "end": previous_event["end"]}

                    new_tasks = generate_tasks(goal.strip(), deadline, daily_minutes, "；".join(x for x in [blocked_text, fixed_note] if x))
                    new_batch_id = uuid.uuid4().hex
                    for new_task in new_tasks:
                        new_task["project"] = goal.strip()
                        new_task["deadline"] = deadline.isoformat()
                        new_task["batch_id"] = new_batch_id
                    st.session_state.tasks.extend(new_tasks)
                    st.session_state.calendar_overrides = previous_overrides
                    all_deadlines = [date.fromisoformat(task["deadline"]) for task in st.session_state.tasks if task.get("deadline")]
                    st.session_state.last_goal = goal.strip()
                    st.session_state.last_deadline = max(all_deadlines, default=deadline)
                    st.session_state.last_daily_minutes = daily_minutes
                    st.session_state.last_daily_start = daily_start
                    st.session_state.last_daily_end = daily_end
                    st.session_state.last_blocked = ",".join(sorted(set(filter(None, [*previous_blocked_text.split(","), *blocked_text.split(",")]))))
                    st.session_state.calendar_change_signature = ""
                    st.session_state.calendar_message = ""
                    st.success("計畫已建立！")
                except Exception as exc:
                    st.error(str(exc))
    st.divider()
    st.caption("任務保存在目前工作階段。使用下載按鈕備份 JSON。")
    with st.expander("匯入之前的 JSON 備份"):
        backup_file = st.file_uploader("選擇先前下載的計畫", type=["json"], key="sidebar_import_json")
        if backup_file is not None and st.button("匯入並繼續", key="sidebar_import_button", use_container_width=True):
            try:
                imported = json.loads(backup_file.getvalue().decode("utf-8-sig"))
                if not isinstance(imported, dict) or not isinstance(imported.get("tasks", []), list):
                    raise ValueError("檔案格式不符，找不到任務清單。")
                st.session_state.tasks = imported.get("tasks", [])
                st.session_state.last_goal = imported.get("goal", "匯入的行動計畫")
                st.session_state.last_deadline = date.fromisoformat(imported["deadline"]) if imported.get("deadline") else date.today() + timedelta(days=7)
                if imported.get("daily_start") and imported.get("daily_end"):
                    st.session_state.last_daily_start = time.fromisoformat(imported["daily_start"])
                    st.session_state.last_daily_end = time.fromisoformat(imported["daily_end"])
                elif imported.get("daily_minutes"):
                    st.session_state.last_daily_start = time(9, 0)
                    st.session_state.last_daily_end = (datetime.combine(date.today(), time(9, 0)) + timedelta(minutes=min(870, int(imported["daily_minutes"])))).time()
                else:
                    st.session_state.last_daily_start, st.session_state.last_daily_end = time(9, 0), time(21, 0)
                st.session_state.calendar_overrides = imported.get("calendar_overrides", {})
                st.session_state.calendar_change_signature = ""
                st.session_state.fixed_events = imported.get("fixed_events", [])
                st.session_state.one_time_events = imported.get("one_time_events", [])
                st.session_state.last_blocked = imported.get("blocked_dates", "")
                st.success("已載入備份並繼續進度。")
                st.rerun()
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
                st.error(f"無法匯入這個 JSON：{exc}")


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
    latest_goal = st.session_state.get("last_goal", "我的行動計畫")
    project_names = list(dict.fromkeys(task.get("project", latest_goal) for task in st.session_state.tasks))
    current_goal = latest_goal if len(project_names) <= 1 else f"{len(project_names)} 個目標的行動計畫"
    current_deadline = st.session_state.get("last_deadline", date.today() + timedelta(days=7))
    current_daily_start = st.session_state.get("last_daily_start", time(9, 0))
    current_daily_end = st.session_state.get("last_daily_end", time(21, 0))
    current_daily = int((datetime.combine(date.today(), current_daily_end) - datetime.combine(date.today(), current_daily_start)).total_seconds() // 60)
    blocked_dates = parse_blocked_dates(st.session_state.get("last_blocked", ""))
    today = date.today()
    plan, unscheduled = build_schedule(st.session_state.tasks, today, current_deadline, current_daily_start, current_daily_end, blocked_dates, st.session_state.fixed_events, st.session_state.one_time_events, st.session_state.calendar_overrides)
    events = calendar_events(plan, st.session_state.calendar_overrides, today, current_deadline, st.session_state.fixed_events, st.session_state.one_time_events)
    visible_plan = plan_from_events(events)

    st.markdown(f"### {current_goal}")
    if len(project_names) > 1:
        st.caption("目前目標：" + "、".join(project_names))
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
        st.caption("每次 AI 拆解的任務每天最多一項；不同批次可排在同一天的不重疊時段。任務會顯示確切起訖時間，也可拖曳改期。")
        project_labels = list(dict.fromkeys(task.get("project", latest_goal) for task in st.session_state.tasks))
        legend = [f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:16px"><i style="width:9px;height:9px;border-radius:50%;background:{color_for_project(project)};display:inline-block"></i>{project}</span>' for project in project_labels]
        legend.extend([
            '<span style="display:inline-flex;align-items:center;gap:6px;margin-right:16px"><i style="width:9px;height:9px;border-radius:50%;background:#C58A22;display:inline-block"></i>每週固定行程</span>',
            '<span style="display:inline-flex;align-items:center;gap:6px;margin-right:16px"><i style="width:9px;height:9px;border-radius:50%;background:#8B5E91;display:inline-block"></i>單次行程</span>',
        ])
        st.markdown(" ".join(legend), unsafe_allow_html=True)
        if st.session_state.calendar_message:
            st.info(st.session_state.calendar_message)
        try:
            from streamlit_calendar import calendar
            calendar_result = calendar(
                events=events,
                options={
                    "initialView": "dayGridMonth", "initialDate": today.isoformat(),
                    "editable": True, "eventStartEditable": True, "eventDurationEditable": False,
                    "headerToolbar": {"left": "today prev,next", "center": "title", "right": "dayGridMonth,timeGridWeek,timeGridDay"},
                    "timeZone": "local", "dayMaxEvents": 4, "height": 690, "displayEventTime": False,
                },
                callbacks=["eventChange"],
                custom_css="""
                .fc-event-title, .fc-event-title-container {
                    white-space: pre-line !important;
                    line-height: 1.25 !important;
                }
                .fc-daygrid-event .fc-event-title {
                    display: block !important;
                }
                .fc-daygrid-event-dot {
                    border-width: 6px !important;
                }
                """,
                key=f"dailyplanner_calendar_{st.session_state.calendar_instance}",
            )
            if isinstance(calendar_result, dict) and calendar_result.get("callback") == "eventChange":
                changed = calendar_result.get("eventChange", {}).get("event", {})
                signature = "|".join(str(changed.get(field, "")) for field in ["id", "start", "end"])
                if signature and signature != st.session_state.calendar_change_signature:
                    st.session_state.calendar_change_signature = signature
                    candidate_events = [dict(event) for event in events]
                    for candidate in candidate_events:
                        if candidate.get("id") == changed.get("id"):
                            candidate.update({"start": changed.get("start"), "end": changed.get("end")})
                            break
                    updated, error = apply_calendar_changes(candidate_events, st.session_state.calendar_overrides, current_deadline, current_daily_start, current_daily_end, blocked_dates)
                    st.session_state.calendar_instance += 1
                    if error:
                        st.session_state.calendar_message = error + " 月曆已還原到拖曳前的位置。"
                    else:
                        st.session_state.calendar_overrides = updated
                        st.session_state.calendar_message = "已更新任務日期與時段。"
                    st.rerun()
        except ImportError:
            st.error("月曆元件尚未安裝。請確認 requirements.txt 包含 streamlit-calendar。")
        except Exception as exc:
            st.error(f"月曆載入失敗：{exc}")

    with tab_plan:
        st.markdown("#### 接下來的行動")
        st.caption("每次 AI 拆解的任務每天最多一項；不同批次可在同一天錯開時段。較長任務可跨日續排。")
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
                    if task.get("project"):
                        st.caption(f"{task['project']}｜截止 {task.get('deadline', '未設定')}")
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
        export_data = {"goal": current_goal, "deadline": current_deadline.isoformat(), "daily_start": current_daily_start.isoformat(), "daily_end": current_daily_end.isoformat(), "blocked_dates": st.session_state.get("last_blocked", ""), "tasks": st.session_state.tasks, "calendar_overrides": st.session_state.calendar_overrides, "fixed_events": st.session_state.fixed_events, "one_time_events": st.session_state.one_time_events}
        st.download_button("下載任務備份（JSON）", data=json.dumps(export_data, ensure_ascii=False, indent=2), file_name="daywell_plan.json", mime="application/json")
        st.markdown("#### 使用提醒")
        st.write("AI 提供任務拆解與估時建議，請按自己的狀況檢查並修改。Python 依每日可安排時段計算任務時間，月曆可拖曳改期；若工作量太多，未排入的時間會顯示在每日計畫中。")
        st.caption(f"AI 模型：Groq `{MODEL_ID}`。沒有 API 金鑰時會以內建範例任務展示。")

st.divider()
st.caption("DailyPlanner · 每一次只安排下一步，就能穩穩向前。")

# Persist the current plan in this browser's localStorage. No user data is sent to GitHub.
payload = {
    "goal": st.session_state.get("last_goal", ""),
    "deadline": st.session_state.get("last_deadline", date.today() + timedelta(days=7)).isoformat(),
    "daily_start": st.session_state.get("last_daily_start", time(9, 0)).isoformat(),
    "daily_end": st.session_state.get("last_daily_end", time(21, 0)).isoformat(),
    "blocked_dates": st.session_state.get("last_blocked", ""),
    "tasks": st.session_state.tasks,
    "fixed_events": st.session_state.fixed_events,
    "one_time_events": st.session_state.one_time_events,
    "calendar_overrides": st.session_state.calendar_overrides,
}
if local_store.get("dailyplanner_data") != payload:
    local_store["dailyplanner_data"] = payload
