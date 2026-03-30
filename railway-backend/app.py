"""
Digital OD System — Flask Backend (Railway) — Option 2
=======================================================
Firebase Project: od-system-4c5df

Option 2: Flask serves BOTH frontend and backend from one Railway URL.
  - Visit /         → serves static/index.html
  - Visit /api/*    → Flask API routes
  - Visit /css/*    → serves static/css/
  - Visit /js/*     → serves static/js/

QUICK CONFIG (Railway env vars):
  ┌─────────────────────────────────────────────────────────┐
  │  FIREBASE_CREDS  = <paste serviceAccountKey.json>       │
  │  DEBUG           = false                                │
  │  (No ALLOWED_ORIGIN needed — same origin now!)          │
  └─────────────────────────────────────────────────────────┘
"""

from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials, firestore
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                 Table, TableStyle, HRFlowable)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
import io, datetime, random, string, os, json

# ─────────────────────────────────────────────────────────────
# ⚡ ONE-LINE DEBUG TOGGLE
#    Set DEBUG=true in Railway env vars to enable debug mode.
# ─────────────────────────────────────────────────────────────
DEBUG_MODE = os.environ.get("DEBUG", "false").lower() == "true"

# ─────────────────────────────────────────────────────────────
# FLASK SETUP
# static_folder points to the static/ directory next to app.py
# ─────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="static", static_url_path="")

# CORS — allow all since frontend and backend are same origin now
CORS(app)

# ─────────────────────────────────────────────────────────────
# SERVE FRONTEND
# ─────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the main index.html"""
    return send_from_directory(app.static_folder, "index.html")

@app.route("/<path:path>")
def static_files(path):
    """Serve any static file (css, js, images).
    Falls back to index.html for any unknown route (SPA support)."""
    full_path = os.path.join(app.static_folder, path)
    if os.path.exists(full_path):
        return send_from_directory(app.static_folder, path)
    # Fallback to index.html for SPA routing
    return send_from_directory(app.static_folder, "index.html")

# ─────────────────────────────────────────────────────────────
# CONSISTENT ERROR / OK HELPERS
# ─────────────────────────────────────────────────────────────
def err(message, status=400, code=None):
    payload = {"success": False, "message": message}
    if code:
        payload["code"] = code
    return jsonify(payload), status

def ok(data: dict):
    return jsonify({"success": True, **data})

def debug_log(*args):
    if DEBUG_MODE:
        print("[DEBUG]", *args)

# ─────────────────────────────────────────────────────────────
# FIREBASE INIT
# Priority: FIREBASE_CREDS env var → serviceAccountKey.json → ADC
# ─────────────────────────────────────────────────────────────
FIREBASE_READY = False
db = None

def init_firebase():
    global db, FIREBASE_READY

    # Option 1: FIREBASE_CREDS env var (Railway — recommended)
    firebase_creds_json = os.environ.get("FIREBASE_CREDS")
    if firebase_creds_json:
        try:
            cred_dict = json.loads(firebase_creds_json)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred, {"projectId": "od-system-4c5df"})
            db = firestore.client()
            FIREBASE_READY = True
            print("✅ Firebase connected via FIREBASE_CREDS env var")
            return
        except Exception as e:
            print(f"⚠️  FIREBASE_CREDS parse failed: {e}")

    # Option 2: serviceAccountKey.json (local dev)
    sa_path = os.path.join(os.path.dirname(__file__), "serviceAccountKey.json")
    if os.path.exists(sa_path):
        try:
            cred = credentials.Certificate(sa_path)
            firebase_admin.initialize_app(cred, {"projectId": "od-system-4c5df"})
            db = firestore.client()
            FIREBASE_READY = True
            print("✅ Firebase connected via serviceAccountKey.json")
            return
        except Exception as e:
            print(f"⚠️  serviceAccountKey.json init failed: {e}")

    # Option 3: Application Default Credentials
    try:
        cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred, {"projectId": "od-system-4c5df"})
        db = firestore.client()
        FIREBASE_READY = True
        print("✅ Firebase connected via Application Default Credentials")
    except Exception as e:
        print(f"⚠️  Firebase not connected ({e})")
        print("   → Running in DEMO mode (in-memory DB — data lost on restart)")

init_firebase()

# ─────────────────────────────────────────────────────────────
# DEMO DB — only used when Firebase is unavailable
# ─────────────────────────────────────────────────────────────
if not FIREBASE_READY:
    DEMO_DB = {
        "users": {
            "ADMIN001": {"id": "ADMIN001", "pass": "admin123", "role": "admin",     "name": "System Administrator", "dept": "IT"},
            "HOD1001":  {"id": "HOD1001",  "pass": "hod123",   "role": "hod",       "name": "Prof. Ramesh Kumar",   "dept": "CSE"},
            "PROF1001": {"id": "PROF1001", "pass": "prof123",  "role": "professor", "name": "Dr. Priya Sharma",     "dept": "CSE"},
            "STU2001":  {"id": "STU2001",  "pass": "stu123",   "role": "student",   "name": "Arjun Rajan",          "dept": "CSE – 3rd Year"},
        },
        "od_requests": {}
    }

# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def generate_password(length=10):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choices(chars, k=length))

def now_iso():
    return datetime.datetime.utcnow().isoformat()

def get_user(user_id):
    if not user_id:
        return None
    if FIREBASE_READY:
        doc = db.collection("users").document(user_id).get()
        return doc.to_dict() if doc.exists else None
    return DEMO_DB["users"].get(user_id)

def get_request(req_id):
    if not req_id:
        return None
    if FIREBASE_READY:
        doc = db.collection("od_requests").document(req_id).get()
        return doc.to_dict() if doc.exists else None
    return DEMO_DB["od_requests"].get(req_id)

def require_role(*roles):
    caller_id = request.headers.get("X-User-Id", "").strip()
    debug_log(f"require_role({roles}) — caller_id={caller_id!r}")
    if not caller_id:
        return None
    caller = get_user(caller_id)
    if not caller or caller.get("role") not in roles:
        return None
    return caller

def validate_fields(data, *required):
    for field in required:
        val = data.get(field, "")
        if not (val and str(val).strip()):
            return field
    return None

# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────
@app.route("/api/login", methods=["POST"])
def login():
    data     = request.get_json(silent=True) or {}
    user_id  = data.get("userId",   "").strip()
    password = data.get("password", "")

    if not user_id or not password:
        return err("userId and password are required", 400, "MISSING_FIELDS")

    user = get_user(user_id)
    if not user or user.get("pass") != password:
        return err("Invalid credentials", 401, "INVALID_CREDENTIALS")

    safe = {k: v for k, v in user.items() if k != "pass"}
    debug_log(f"Login OK — {user_id} ({user.get('role')})")
    return ok({"user": safe})

# ─────────────────────────────────────────────────────────────
# ADMIN — Create User
# ─────────────────────────────────────────────────────────────
@app.route("/api/admin/create-user", methods=["POST"])
def create_user():
    caller = require_role("admin")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    role = data.get("role", "student")
    dept = data.get("dept", "").strip()

    missing = validate_fields(data, "name", "dept")
    if missing:
        return err(f"'{missing}' is required", 400, "MISSING_FIELDS")
    if role not in ("student", "professor", "hod"):
        return err("role must be student, professor, or hod", 400, "INVALID_ROLE")

    prefix_map = {"professor": "PROF", "student": "STU", "hod": "HOD"}
    new_id     = prefix_map[role] + str(random.randint(1000, 9999))
    password   = generate_password()

    user_doc = {
        "id": new_id, "pass": password, "role": role,
        "name": name, "dept": dept,
        "createdAt": now_iso(), "createdBy": caller["id"]
    }

    if FIREBASE_READY:
        db.collection("users").document(new_id).set(user_doc)
    else:
        DEMO_DB["users"][new_id] = user_doc

    debug_log(f"Created user {new_id} ({role})")
    return ok({"credentials": {"id": new_id, "password": password, "role": role, "name": name, "dept": dept}})

# ─────────────────────────────────────────────────────────────
# ADMIN — All Users
# ─────────────────────────────────────────────────────────────
@app.route("/api/admin/users", methods=["GET"])
def get_all_users():
    caller = require_role("admin")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs  = db.collection("users").where("role", "in", ["student", "professor", "hod"]).stream()
        users = [d.to_dict() for d in docs]
    else:
        users = [u for u in DEMO_DB["users"].values() if u.get("role") != "admin"]

    return ok({"users": users})

# ─────────────────────────────────────────────────────────────
# PROFESSORS — for student dropdown
# ─────────────────────────────────────────────────────────────
@app.route("/api/professors", methods=["GET"])
def get_professors():
    if FIREBASE_READY:
        docs  = db.collection("users").where("role", "==", "professor").stream()
        profs = [{"id": d.id, "name": d.to_dict().get("name"), "dept": d.to_dict().get("dept")} for d in docs]
    else:
        profs = [{"id": u["id"], "name": u["name"], "dept": u.get("dept")}
                 for u in DEMO_DB["users"].values() if u.get("role") == "professor"]
    return ok({"professors": profs})

# ─────────────────────────────────────────────────────────────
# STUDENT — Submit OD
# ─────────────────────────────────────────────────────────────
@app.route("/api/student/submit-od", methods=["POST"])
def submit_od():
    caller = require_role("student")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    data = request.get_json(silent=True) or {}

    missing = validate_fields(data, "reason", "date", "assignedProfId")
    if missing:
        return err(f"'{missing}' is required", 400, "MISSING_FIELDS")

    reason           = data["reason"].strip()
    date             = data["date"].strip()
    duration         = data.get("duration", "Full Day")
    details          = data.get("details", "").strip()
    assigned_prof_id = data["assignedProfId"].strip()

    prof = get_user(assigned_prof_id)
    if not prof or prof.get("role") != "professor":
        return err("Selected professor not found", 400, "INVALID_PROFESSOR")

    req_id = "OD" + str(int(datetime.datetime.utcnow().timestamp() * 1000))
    od_doc = {
        "id": req_id,
        "studentId":        caller["id"],
        "studentName":      caller.get("name"),
        "studentDept":      caller.get("dept"),
        "assignedProfId":   assigned_prof_id,
        "assignedProfName": prof.get("name"),
        "reason": reason, "date": date, "duration": duration, "details": details,
        "status":         "hod_pending",
        "hodStatus":      "pending",
        "profStatus":     None,
        "submittedAt":    now_iso(),
        "hodProcessedAt": None, "hodId": None, "hodName": None,
        "professorId":    None, "professorName": None,
        "processedAt":    None, "docGenerated": False
    }

    if FIREBASE_READY:
        db.collection("od_requests").document(req_id).set(od_doc)
    else:
        DEMO_DB["od_requests"][req_id] = od_doc

    debug_log(f"OD submitted: {req_id} by {caller['id']}")
    return ok({"requestId": req_id})

# ─────────────────────────────────────────────────────────────
# STUDENT — My Requests
# ─────────────────────────────────────────────────────────────
@app.route("/api/student/my-requests", methods=["GET"])
def get_my_requests():
    caller = require_role("student")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs = db.collection("od_requests").where("studentId", "==", caller["id"]).stream()
        reqs = [d.to_dict() for d in docs]
    else:
        reqs = [r for r in DEMO_DB["od_requests"].values() if r.get("studentId") == caller["id"]]

    return ok({"requests": sorted(reqs, key=lambda x: x.get("submittedAt", ""), reverse=True)})

# ─────────────────────────────────────────────────────────────
# HOD — Pending
# ─────────────────────────────────────────────────────────────
@app.route("/api/hod/pending", methods=["GET"])
def hod_pending():
    caller = require_role("hod")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs = db.collection("od_requests").where("status", "==", "hod_pending").stream()
        reqs = [d.to_dict() for d in docs]
    else:
        reqs = [r for r in DEMO_DB["od_requests"].values() if r.get("status") == "hod_pending"]

    return ok({"requests": sorted(reqs, key=lambda x: x.get("submittedAt", ""), reverse=True)})

# ─────────────────────────────────────────────────────────────
# HOD — Process
# ─────────────────────────────────────────────────────────────
@app.route("/api/hod/process/<req_id>", methods=["POST"])
def hod_process(req_id):
    caller = require_role("hod")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    data   = request.get_json(silent=True) or {}
    action = data.get("action")

    if action not in ("hod_approved", "hod_rejected"):
        return err("action must be hod_approved or hod_rejected", 400, "INVALID_ACTION")

    od_req = get_request(req_id)
    if not od_req:
        return err("Request not found", 404, "NOT_FOUND")
    if od_req.get("status") != "hod_pending":
        return err("Already processed by HOD", 409, "ALREADY_PROCESSED")

    new_status = "pending" if action == "hod_approved" else "hod_rejected"
    update = {
        "status":         new_status,
        "hodStatus":      "approved" if action == "hod_approved" else "rejected",
        "hodProcessedAt": now_iso(),
        "hodId":          caller["id"],
        "hodName":        caller.get("name"),
    }

    if FIREBASE_READY:
        db.collection("od_requests").document(req_id).update(update)
    else:
        DEMO_DB["od_requests"][req_id].update(update)

    debug_log(f"HOD {action} → {req_id}")
    return ok({"status": new_status})

# ─────────────────────────────────────────────────────────────
# HOD — History
# ─────────────────────────────────────────────────────────────
@app.route("/api/hod/history", methods=["GET"])
def hod_history():
    caller = require_role("hod")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs = db.collection("od_requests").where("hodStatus", "in", ["approved", "rejected"]).stream()
        reqs = [d.to_dict() for d in docs]
    else:
        reqs = [r for r in DEMO_DB["od_requests"].values() if r.get("hodStatus") in ("approved", "rejected")]

    return ok({"requests": sorted(reqs, key=lambda x: x.get("hodProcessedAt", ""), reverse=True)})

# ─────────────────────────────────────────────────────────────
# PROFESSOR — Pending
# ─────────────────────────────────────────────────────────────
@app.route("/api/professor/pending", methods=["GET"])
def get_pending():
    caller = require_role("professor")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs = (db.collection("od_requests")
                  .where("assignedProfId", "==", caller["id"])
                  .where("status", "==", "pending")
                  .stream())
        reqs = [d.to_dict() for d in docs]
    else:
        reqs = [r for r in DEMO_DB["od_requests"].values()
                if r.get("assignedProfId") == caller["id"] and r.get("status") == "pending"]

    return ok({"requests": sorted(reqs, key=lambda x: x.get("submittedAt", ""), reverse=True)})

# ─────────────────────────────────────────────────────────────
# PROFESSOR — History
# ─────────────────────────────────────────────────────────────
@app.route("/api/professor/history", methods=["GET"])
def get_history():
    caller = require_role("professor")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    if FIREBASE_READY:
        docs = (db.collection("od_requests")
                  .where("assignedProfId", "==", caller["id"])
                  .where("status", "in", ["approved", "dismissed"])
                  .stream())
        reqs = [d.to_dict() for d in docs]
    else:
        reqs = [r for r in DEMO_DB["od_requests"].values()
                if r.get("assignedProfId") == caller["id"] and r.get("status") in ("approved", "dismissed")]

    return ok({"requests": sorted(reqs, key=lambda x: x.get("processedAt", ""), reverse=True)})

# ─────────────────────────────────────────────────────────────
# PROFESSOR — Process
# ─────────────────────────────────────────────────────────────
@app.route("/api/professor/process/<req_id>", methods=["POST"])
def process_request(req_id):
    caller = require_role("professor")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    data   = request.get_json(silent=True) or {}
    action = data.get("action")

    if action not in ("approved", "dismissed"):
        return err("action must be approved or dismissed", 400, "INVALID_ACTION")

    od_req = get_request(req_id)
    if not od_req:
        return err("Request not found", 404, "NOT_FOUND")
    if od_req.get("status") != "pending":
        return err("Request must be HOD-approved before professor action", 409, "INVALID_STATE")
    if od_req.get("assignedProfId") != caller["id"]:
        return err("This request is not assigned to you", 403, "FORBIDDEN")

    update = {
        "status":        action,
        "profStatus":    action,
        "processedAt":   now_iso(),
        "professorId":   caller["id"],
        "professorName": caller.get("name"),
        "docGenerated":  action == "approved"
    }

    if FIREBASE_READY:
        db.collection("od_requests").document(req_id).update(update)
    else:
        DEMO_DB["od_requests"][req_id].update(update)

    debug_log(f"Professor {action} → {req_id}")
    return ok({"status": action})

# ─────────────────────────────────────────────────────────────
# DOCUMENT — PDF generation
# ─────────────────────────────────────────────────────────────
@app.route("/api/document/<req_id>", methods=["GET"])
def get_document(req_id):
    caller_id = request.headers.get("X-User-Id", "").strip()
    caller    = get_user(caller_id)

    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    od_req = get_request(req_id)
    if not od_req:
        return err("Request not found", 404, "NOT_FOUND")
    if od_req.get("status") != "approved":
        return err("Only approved requests have a document", 403, "NOT_APPROVED")

    if caller.get("role") == "student" and od_req.get("studentId") != caller_id:
        return err("Access denied", 403, "FORBIDDEN")
    if caller.get("role") == "professor" and od_req.get("assignedProfId") != caller_id:
        return err("Access denied", 403, "FORBIDDEN")

    pdf_buf = generate_od_pdf(od_req)
    pdf_buf.seek(0)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"OD_Certificate_{req_id}.pdf"
    )

def generate_od_pdf(req: dict) -> io.BytesIO:
    buffer = io.BytesIO()
    doc    = SimpleDocTemplate(buffer, pagesize=A4,
                               rightMargin=25*mm, leftMargin=25*mm,
                               topMargin=20*mm,  bottomMargin=20*mm)
    styles = getSampleStyleSheet()

    DARK     = colors.HexColor("#0f0e0c")
    GREEN    = colors.HexColor("#2d6a4f")
    BLUE     = colors.HexColor("#1d4e89")
    MUTED    = colors.HexColor("#7a7469")
    LIGHT_BG = colors.HexColor("#f5f1ea")

    title_style  = ParagraphStyle("OD_Title",  parent=styles["Title"],  fontSize=22, textColor=DARK,  spaceAfter=4,  alignment=TA_CENTER, fontName="Helvetica-Bold")
    sub_style    = ParagraphStyle("OD_Sub",    parent=styles["Normal"], fontSize=11, textColor=MUTED, spaceAfter=0,  alignment=TA_CENTER)
    label_style  = ParagraphStyle("Label",     parent=styles["Normal"], fontSize=10, textColor=MUTED, fontName="Helvetica-Bold", leading=14)
    value_style  = ParagraphStyle("Value",     parent=styles["Normal"], fontSize=10, textColor=DARK,  leading=14)
    sig_style    = ParagraphStyle("Sig",       parent=styles["Normal"], fontSize=16, textColor=BLUE,  fontName="Helvetica-BoldOblique", alignment=TA_RIGHT)
    footer_style = ParagraphStyle("Footer",    parent=styles["Normal"], fontSize=9,  textColor=MUTED, alignment=TA_CENTER)
    intro_style  = ParagraphStyle("intro",     parent=styles["Normal"], fontSize=10, textColor=DARK,  leading=16)

    def field(label, value):
        return [Paragraph(label, label_style), Paragraph(str(value) if value else "—", value_style)]

    def fmt_date(d):
        if not d: return "—"
        try: return datetime.datetime.strptime(d, "%Y-%m-%d").strftime("%d %B %Y")
        except: return d

    def fmt_dt(iso):
        if not iso: return "—"
        try: return datetime.datetime.fromisoformat(iso).strftime("%d %b %Y, %I:%M %p UTC")
        except: return iso

    elements = [
        Paragraph("ON-DUTY CERTIFICATE", title_style),
        Paragraph("Department OD Management System · od-system-4c5df", sub_style),
        Spacer(1, 6*mm),
        HRFlowable(width="100%", thickness=2, color=DARK),
        Spacer(1, 8*mm),
        Paragraph(
            "This is to certify that the following student has been granted On-Duty (OD) leave "
            "permission as detailed below, duly authorized by the HOD and the faculty in charge.",
            intro_style
        ),
        Spacer(1, 6*mm),
    ]

    info_data = [
        field("Student Name",       req.get("studentName")),
        field("Student ID",         req.get("studentId")),
        field("Department",         req.get("studentDept")),
        field("OD Date",            fmt_date(req.get("date", ""))),
        field("Duration",           req.get("duration")),
        field("Purpose / Reason",   req.get("reason")),
    ]
    if req.get("details"):
        info_data.append(field("Additional Details", req.get("details")))
    info_data += [
        field("Assigned Professor", req.get("assignedProfName")),
        field("HOD Approved By",    req.get("hodName")),
        field("HOD Approved On",    fmt_dt(req.get("hodProcessedAt"))),
        field("Reference Number",   req.get("id")),
        field("Submitted On",       fmt_dt(req.get("submittedAt"))),
        field("Approved On",        fmt_dt(req.get("processedAt"))),
        field("Approved By",        req.get("professorName")),
    ]

    info_table = Table(info_data, colWidths=[55*mm, None])
    info_table.setStyle(TableStyle([
        ("BACKGROUND",     (0,0), (-1,-1), colors.white),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [colors.white, LIGHT_BG]),
        ("VALIGN",         (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",     (0,0), (-1,-1), 7),
        ("BOTTOMPADDING",  (0,0), (-1,-1), 7),
        ("LEFTPADDING",    (0,0), (-1,-1), 8),
        ("RIGHTPADDING",   (0,0), (-1,-1), 8),
        ("LINEBELOW",      (0,0), (-1,-1), 0.5, colors.HexColor("#e8e4db")),
    ]))

    elements += [
        info_table,
        Spacer(1, 10*mm),
        HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#d4cfc6")),
        Spacer(1, 6*mm),
    ]

    sig_data = [[
        Paragraph("This document is digitally generated and authenticated.", footer_style),
        Paragraph(req.get("professorName", ""), sig_style)
    ]]
    sig_tbl = Table(sig_data, colWidths=["60%","40%"])
    sig_tbl.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"BOTTOM"),("LINEABOVE",(1,0),(1,0),1,DARK)]))
    elements.append(sig_tbl)

    sub_data = [[
        Paragraph(f"Ref: {req.get('id','')}", footer_style),
        Paragraph(f"{req.get('professorName','')}<br/>Authorizing Faculty",
                  ParagraphStyle("SigSub", parent=styles["Normal"], fontSize=9, textColor=MUTED, alignment=TA_RIGHT))
    ]]
    sub_tbl = Table(sub_data, colWidths=["60%","40%"])
    sub_tbl.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
    elements.append(sub_tbl)
    elements.append(Spacer(1, 8*mm))

    def add_watermark(canvas_obj, doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica-Bold", 72)
        canvas_obj.setFillColor(colors.Color(0.18, 0.42, 0.31, alpha=0.07))
        canvas_obj.translate(105*mm, 148.5*mm)
        canvas_obj.rotate(35)
        canvas_obj.drawCentredString(0, 0, "APPROVED")
        canvas_obj.restoreState()
        canvas_obj.saveState()
        canvas_obj.setStrokeColor(GREEN)
        canvas_obj.setFillColor(colors.Color(0.18, 0.42, 0.31, alpha=0.0))
        canvas_obj.setLineWidth(2.5)
        canvas_obj.roundRect(135*mm, 245*mm, 55*mm, 20*mm, 3)
        canvas_obj.setFont("Helvetica-Bold", 16)
        canvas_obj.setFillColor(GREEN)
        canvas_obj.drawCentredString(162.5*mm, 252*mm, "APPROVED")
        canvas_obj.restoreState()

    doc.build(elements, onFirstPage=add_watermark, onLaterPages=add_watermark)
    return buffer

# ─────────────────────────────────────────────────────────────
# ADMIN — Change Password
# ─────────────────────────────────────────────────────────────
@app.route("/api/admin/change-password", methods=["POST"])
def change_password():
    caller = require_role("admin")
    if not caller:
        return err("Unauthorized", 403, "UNAUTHORIZED")

    data             = request.get_json(silent=True) or {}
    current_password = data.get("currentPassword", "")
    new_password     = data.get("newPassword", "")

    if not current_password or not new_password:
        return err("Both currentPassword and newPassword are required", 400, "MISSING_FIELDS")
    if len(new_password) < 8:
        return err("Password must be at least 8 characters", 400, "PASSWORD_TOO_SHORT")
    if current_password == new_password:
        return err("New password must differ from current", 400, "SAME_PASSWORD")
    if caller.get("pass") != current_password:
        return err("Current password is incorrect", 401, "WRONG_PASSWORD")

    if FIREBASE_READY:
        db.collection("users").document(caller["id"]).update({
            "pass": new_password, "passwordChangedAt": now_iso()
        })
    else:
        DEMO_DB["users"][caller["id"]]["pass"] = new_password

    debug_log(f"Password changed for {caller['id']}")
    return ok({"message": "Password updated successfully"})

# ─────────────────────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health():
    return ok({
        "status":    "ok",
        "firebase":  FIREBASE_READY,
        "debug":     DEBUG_MODE,
        "project":   "od-system-4c5df",
        "timestamp": now_iso()
    })

# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# Railway injects $PORT automatically.
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"🚀 OD System — http://0.0.0.0:{port}")
    print(f"   Firebase : {'✅ Connected' if FIREBASE_READY else '⚠️  Demo mode'}")
    print(f"   Debug    : {'✅ ON' if DEBUG_MODE else '🔒 OFF'}")
    print(f"   Serving  : static/ folder at /")
    app.run(host="0.0.0.0", debug=DEBUG_MODE, port=port)
