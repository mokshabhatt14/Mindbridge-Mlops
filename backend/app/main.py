"""
MindBridge FastAPI Backend
"""

from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import datetime
import hmac
import json
import os
import re
import sqlite3
from typing import List, Literal

from dotenv import load_dotenv

from app.nlp import classify_text
from app.ml_model import compute_support_level
from app.auth import create_token, hash_password, read_token, verify_password
from app.database import connection, initialize_database
from app.music import LANGUAGES, recommend

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = FastAPI(
    title="MindBridge API",
    description="AI-assisted mental health support navigation for higher education students. "
                "This is an academic prototype — NOT a clinical diagnostic system.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class CheckInRequest(BaseModel):
    mood: Optional[float] = 3
    overwhelm: Optional[float] = 3
    concentration: Optional[float] = 3
    connection: Optional[float] = 3
    overall: Optional[float] = 3
    mood_label: Optional[str] = ""
    sleep: Optional[float] = 3
    social_support: Optional[float] = 3
    note: Optional[str] = Field(default="", max_length=2000)


class AnalyzeRequest(BaseModel):
    text: str
    assessment: Optional[dict] = {}


class StudentSignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class StudentLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class StaffLoginRequest(BaseModel):
    role: Literal["counselor", "clubs"]
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AppointmentRequest(BaseModel):
    counselor: str = Field(min_length=2, max_length=120)
    preferred_date: str
    preferred_time: str = Field(min_length=1, max_length=40)
    message: str = Field(default="", max_length=2000)


class AppointmentDecisionRequest(BaseModel):
    status: Literal["accepted", "rejected"]


class ClubEventRequest(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    organizer: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    event_date: str
    event_time: str = Field(min_length=2, max_length=40)
    venue: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)


class EventRegistrationRequest(BaseModel):
    registration_open: bool


class MusicPreferencesRequest(BaseModel):
    languages: List[str] = Field(default_factory=lambda: ["Any"])
    genres: List[str] = Field(default_factory=lambda: ["Any"])


class MusicRecommendationsRequest(BaseModel):
    mood: Optional[str] = ""
    languages: List[str] = Field(default_factory=lambda: ["Any"])
    limit: int = Field(default=6, ge=1, le=12)
    surprise: bool = False


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.on_event("startup")
def startup():
    initialize_database()


def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    user = read_token(authorization[7:])
    if user is None:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    return user


def require_role(role):
    def check_role(user=Depends(current_user)):
        if user.get("role") != role:
            raise HTTPException(status_code=403, detail="You do not have permission to access this resource.")
        return user
    return check_role


def require_any_role(*roles):
    def check_role(user=Depends(current_user)):
        if user.get("role") not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to access this resource.")
        return user
    return check_role


def user_response(user_id, role, name, email):
    return {
        "token": create_token(user_id, role, name, email),
        "user": {"id": str(user_id), "role": role, "name": name, "email": email},
    }


def normalized_email(email):
    normalized = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return normalized


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.utcnow().isoformat()}


@app.post("/api/auth/student/signup", status_code=201)
def student_signup(data: StudentSignupRequest):
    email = normalized_email(data.email)
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="Please enter your name.")
    try:
        with connection() as conn:
            cursor = conn.execute(
                "INSERT INTO students (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (
                    name,
                    email,
                    hash_password(data.password),
                    datetime.datetime.now(datetime.timezone.utc).isoformat(),
                ),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        raise
    return user_response(user_id, "student", name, email)


@app.post("/api/auth/student/login")
def student_login(data: StudentLoginRequest):
    with connection() as conn:
        user = conn.execute(
            "SELECT id, name, email, password_hash FROM students WHERE email = ?",
            (normalized_email(data.email),),
        ).fetchone()
    if user is None or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return user_response(user["id"], "student", user["name"], user["email"])


@app.post("/api/auth/admin/login")
def admin_login(data: AdminLoginRequest):
    admin_email = os.environ.get("MINDBRIDGE_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("MINDBRIDGE_ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        raise HTTPException(status_code=503, detail="Admin login has not been configured.")
    email = normalized_email(data.email)
    if not hmac.compare_digest(email, admin_email) or not hmac.compare_digest(
        data.password, admin_password
    ):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return user_response("admin", "admin", "Administrator", email)


@app.post("/api/auth/staff/login")
def staff_login(data: StaffLoginRequest):
    credentials = {
        "counselor": ("MINDBRIDGE_COUNSELLOR_EMAIL", "MINDBRIDGE_COUNSELLOR_PASSWORD", "Counselling Team"),
        "clubs": ("MINDBRIDGE_CLUBS_EMAIL", "MINDBRIDGE_CLUBS_PASSWORD", "Campus Clubs"),
    }
    if data.role not in credentials:
        raise HTTPException(status_code=422, detail="Choose a valid staff portal.")
    email_key, password_key, name = credentials[data.role]
    configured_email = os.environ.get(email_key, "").strip().lower()
    configured_password = os.environ.get(password_key, "")
    if not configured_email or not configured_password:
        raise HTTPException(status_code=503, detail="This staff portal has not been configured.")
    email = normalized_email(data.email)
    if not hmac.compare_digest(email, configured_email) or not hmac.compare_digest(
        data.password, configured_password
    ):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return user_response(data.role, data.role, name, email)


@app.post("/api/checkin")
def checkin(data: CheckInRequest, user=Depends(require_role("student"))):
    assessment = data.model_dump()
    ml_result = compute_support_level(assessment)
    mood_label = assessment.get("mood_label", "").strip()
    with connection() as conn:
        conn.execute(
            """INSERT INTO checkins
               (student_id, mood, mood_score, overwhelm, concentration, connection,
                sleep, overall, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                int(user["sub"]),
                mood_label,
                float(assessment.get("mood", 3)),
                float(assessment.get("overwhelm", 3)),
                float(assessment.get("concentration", 3)),
                float(assessment.get("connection", 3)),
                float(assessment.get("sleep", 3)),
                float(assessment.get("overall", 3)),
                assessment.get("note", "").strip(),
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
    return {
        "received": assessment,
        **ml_result,
        "message": "Check-in recorded successfully.",
        "disclaimer": "MindBridge does not diagnose mental-health conditions. "
                      "Your responses suggest areas that may benefit from support.",
    }


@app.get("/api/checkins")
def list_checkins(user=Depends(require_role("student"))):
    with connection() as conn:
        rows = conn.execute(
            """SELECT id, mood, mood_score, overwhelm, concentration, connection,
                      sleep, overall, note, created_at
               FROM checkins WHERE student_id = ? ORDER BY created_at DESC LIMIT 20""",
            (int(user["sub"]),),
        ).fetchall()
    return {"checkins": [dict(row) for row in rows]}


@app.post("/api/analyze")
def analyze(data: AnalyzeRequest, user=Depends(require_role("student"))):
    nlp_result = classify_text(data.text)
    assessment = data.assessment or {}
    ml_result = compute_support_level(assessment)

    concern = nlp_result["concern"]
    support_level = ml_result["support_level"]

    # Merge recommendations — deduplicate
    seen = set()
    merged_recs = []
    for r in (nlp_result.get("recommendations", []) or []) + ml_result["recommendations"]:
        if r not in seen:
            seen.add(r)
            merged_recs.append(r)

    # Add concern-specific recommendations
    concern_recs = {
        "Academic Stress": ["Academic mentoring", "Study skills resources"],
        "Examination Stress": ["Examination preparation support", "Academic mentoring"],
        "Loneliness": ["Peer support groups", "Campus community events"],
        "Adjustment Difficulties": ["Student orientation resources", "Peer mentoring"],
        "General Emotional Well-being": ["Wellness activities", "Counseling services"],
    }
    for r in concern_recs.get(concern, []):
        if r not in seen:
            seen.add(r)
            merged_recs.append(r)

    return {
        "concern": concern,
        "observed_areas": nlp_result["observed_areas"],
        "support_level": support_level,
        "well_being_score": ml_result["well_being_score"],
        "description": ml_result["description"],
        "recommendations": merged_recs[:6],
        "mood_overview": assessment.get("mood_label", "") or "Current emotional state",
        "strengths": [
            "You took time to reflect on how you are doing.",
            *(
                ["Your sleep and energy responses indicate a steady area."]
                if float(assessment.get("sleep", 3) or 3) >= 3
                else []
            ),
            *(
                ["Your social connection response suggests support may already be available."]
                if float(assessment.get("social_support", assessment.get("connection", 3)) or 3) >= 3
                else []
            ),
        ],
        "support_areas": [
            "Academic pressure" if float(assessment.get("overwhelm", 3) or 3) >= 4 else None,
            "Rest and energy" if float(assessment.get("sleep", 3) or 3) <= 2 else None,
            "Social connection" if float(assessment.get("social_support", assessment.get("connection", 3)) or 3) <= 2 else None,
        ],
        "disclaimer": "Your responses suggest areas that may benefit from support. "
                      "MindBridge does not diagnose mental-health conditions.",
    }


@app.put("/api/music/preferences")
def save_music_preferences(
    data: MusicPreferencesRequest,
    user=Depends(require_role("student")),
):
    languages = [language for language in data.languages if language in LANGUAGES]
    genres = data.genres[:20]
    with connection() as conn:
        conn.execute(
            """INSERT INTO music_preferences (student_id, languages, genres, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(student_id) DO UPDATE SET
                 languages = excluded.languages,
                 genres = excluded.genres,
                 updated_at = excluded.updated_at""",
            (
                int(user["sub"]),
                json.dumps(languages or ["Any"]),
                json.dumps(genres or ["Any"]),
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
    return {"languages": languages or ["Any"], "genres": genres or ["Any"]}


@app.get("/api/music/preferences")
def get_music_preferences(user=Depends(require_role("student"))):
    with connection() as conn:
        row = conn.execute(
            "SELECT languages, genres FROM music_preferences WHERE student_id = ?",
            (int(user["sub"]),),
        ).fetchone()
    if row is None:
        return {"languages": ["Any"], "genres": ["Any"]}
    try:
        languages = json.loads(row["languages"])
        genres = json.loads(row["genres"])
    except (TypeError, json.JSONDecodeError):
        languages, genres = ["Any"], ["Any"]
    return {"languages": languages, "genres": genres}


@app.post("/api/music/recommendations")
def music_recommendations(
    data: MusicRecommendationsRequest,
    user=Depends(require_role("student")),
):
    return {
        "recommendations": recommend(
            mood=data.mood,
            languages=data.languages,
            limit=data.limit,
            surprise=data.surprise,
        )
    }


@app.get("/api/trends")
def trends(user=Depends(require_any_role("admin", "counselor", "clubs"))):
    """Returns anonymized, aggregated demo trend data for institutional insights."""
    return {
        "weekly_wellbeing": [
            {"week": "Week 1", "score": 3.1},
            {"week": "Week 2", "score": 2.8},
            {"week": "Week 3", "score": 3.4},
            {"week": "Week 4", "score": 3.7},
        ],
        "concern_distribution": [
            {"concern": "Academic Stress", "percentage": 42},
            {"concern": "Examination Stress", "percentage": 31},
            {"concern": "Loneliness", "percentage": 15},
            {"concern": "Adjustment Difficulties", "percentage": 12},
        ],
        "total_checkins": 248,
        "active_users": 87,
        "common_concern": "Academic Stress",
        "support_navigation_rate": 73,
        "disclaimer": "Aggregated & anonymized insights — no individual student information shown.",
    }


@app.post("/api/appointments", status_code=201)
def create_appointment(data: AppointmentRequest, user=Depends(require_role("student"))):
    try:
        preferred_date = datetime.date.fromisoformat(data.preferred_date)
    except ValueError:
        raise HTTPException(status_code=422, detail="Choose a valid appointment date.")
    if preferred_date < datetime.date.today():
        raise HTTPException(status_code=422, detail="Choose today or a future date.")
    counselor = data.counselor.strip()
    preferred_time = data.preferred_time.strip()
    if not counselor or not preferred_time:
        raise HTTPException(status_code=422, detail="Choose a counsellor and preferred time.")
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO appointments
               (student_id, counselor, preferred_date, preferred_time, message, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                int(user["sub"]),
                counselor,
                preferred_date.isoformat(),
                preferred_time,
                data.message.strip(),
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
        request_id = cursor.lastrowid
    return {"id": request_id, "status": "pending", "message": "Your appointment request has been sent."}


@app.get("/api/appointments")
def list_appointments(user=Depends(current_user)):
    with connection() as conn:
        if user.get("role") == "counselor":
            rows = conn.execute(
                """SELECT a.id, s.name AS student_name, s.email AS student_email,
                          a.counselor, a.preferred_date, a.preferred_time,
                          a.message, a.status, a.created_at
                   FROM appointments a JOIN students s ON s.id = a.student_id
                   ORDER BY a.created_at DESC"""
            ).fetchall()
        elif user.get("role") == "student":
            rows = conn.execute(
                """SELECT id, counselor, preferred_date, preferred_time,
                          message, status, created_at
                   FROM appointments WHERE student_id = ? ORDER BY created_at DESC""",
                (int(user["sub"]),),
            ).fetchall()
        else:
            raise HTTPException(status_code=403, detail="You do not have permission to access this resource.")
    return {"appointments": [dict(row) for row in rows]}


@app.patch("/api/appointments/{appointment_id}")
def decide_appointment(
    appointment_id: int,
    data: AppointmentDecisionRequest,
    user=Depends(require_role("counselor")),
):
    with connection() as conn:
        cursor = conn.execute(
            "UPDATE appointments SET status = ? WHERE id = ? AND status = 'pending'",
            (data.status, appointment_id),
        )
        if cursor.rowcount == 0:
            exists = conn.execute(
                "SELECT 1 FROM appointments WHERE id = ?", (appointment_id,)
            ).fetchone()
            if exists is None:
                raise HTTPException(status_code=404, detail="Appointment request not found.")
            raise HTTPException(status_code=409, detail="This appointment request has already been reviewed.")
    return {"id": appointment_id, "status": data.status}


@app.get("/api/events")
def list_events(user=Depends(require_any_role("student", "clubs"))):
    with connection() as conn:
        rows = conn.execute(
            """SELECT e.id, e.title, e.organizer, e.category, e.event_date,
                      e.event_time, e.venue, e.description, e.registration_open,
                      COUNT(r.id) AS registration_count,
                      CASE WHEN r_student.id IS NULL THEN 0 ELSE 1 END AS is_registered
               FROM club_events e
               LEFT JOIN event_registrations r ON r.event_id = e.id
               LEFT JOIN event_registrations r_student
                 ON r_student.event_id = e.id AND r_student.student_id = ?
               GROUP BY e.id
               ORDER BY e.event_date, e.event_time""",
            (int(user["sub"]) if user.get("role") == "student" else -1,),
        ).fetchall()
    return {"events": [dict(row) for row in rows]}


@app.post("/api/events", status_code=201)
def create_event(data: ClubEventRequest, user=Depends(require_role("clubs"))):
    try:
        event_date = datetime.date.fromisoformat(data.event_date)
    except ValueError:
        raise HTTPException(status_code=422, detail="Choose a valid event date.")
    if event_date < datetime.date.today():
        raise HTTPException(status_code=422, detail="Choose today or a future event date.")
    title = data.title.strip()
    organizer = data.organizer.strip()
    category = data.category.strip()
    event_time = data.event_time.strip()
    venue = data.venue.strip()
    if not all((title, organizer, category, event_time, venue)):
        raise HTTPException(status_code=422, detail="Complete all required event fields.")
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO club_events
               (title, organizer, category, event_date, event_time, venue, description, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                title,
                organizer,
                category,
                event_date.isoformat(),
                event_time,
                venue,
                data.description.strip(),
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
    return {"id": cursor.lastrowid, "registration_open": True}


@app.patch("/api/events/{event_id}/registration")
def set_event_registration(
    event_id: int,
    data: EventRegistrationRequest,
    user=Depends(require_role("clubs")),
):
    with connection() as conn:
        cursor = conn.execute(
            "UPDATE club_events SET registration_open = ? WHERE id = ?",
            (int(data.registration_open), event_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Event not found.")
    return {"id": event_id, "registration_open": data.registration_open}


@app.post("/api/events/{event_id}/registrations", status_code=201)
def register_for_event(event_id: int, user=Depends(require_role("student"))):
    with connection() as conn:
        event = conn.execute(
            "SELECT registration_open FROM club_events WHERE id = ?", (event_id,)
        ).fetchone()
        if event is None:
            raise HTTPException(status_code=404, detail="Event not found.")
        if not event["registration_open"]:
            raise HTTPException(status_code=409, detail="Registration for this event is closed.")
        try:
            conn.execute(
                """INSERT INTO event_registrations (event_id, student_id, registered_at)
                   VALUES (?, ?, ?)""",
                (
                    event_id,
                    int(user["sub"]),
                    datetime.datetime.now(datetime.timezone.utc).isoformat(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(status_code=409, detail="You are already registered for this event.")
            raise
    return {"event_id": event_id, "registered": True}
